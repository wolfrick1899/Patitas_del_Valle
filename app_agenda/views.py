from datetime import datetime, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from app_catalogo.models import Servicio
from app_usuarios.models import Mascota

from .models import Cita
from app_pedidos import carrito

HORA_APERTURA = 8
HORA_CIERRE = 17
DIA_CERRADO = 6
FORMATO_FECHA = '%Y-%m-%dT%H:%M'
ESTADOS_CANCELABLES = ('SOLICITADA', 'CONFIRMADA')


def errores_cita_en_carrito(request, servicio, fecha_texto):
    for reserva in carrito.leer_citas(request):
        if str(reserva.get('servicio_id')) == str(servicio.id) and reserva.get('fecha_hora') == fecha_texto:
            return ['Ese horario ya está en su carrito para este servicio.']
    return []


def validar_cita(servicio, mascota, fecha_texto):
    errores = []
    if mascota is None:
        errores.append('Seleccione una de sus mascotas.')

    try:
        sin_zona = datetime.strptime(fecha_texto, FORMATO_FECHA)
    except (TypeError, ValueError):
        errores.append('Indique una fecha y hora válidas.')
        return None, errores

    fecha_hora = timezone.make_aware(sin_zona)

    
    if fecha_hora <= timezone.now():
        errores.append('No puede seleccionar una fecha u hora que ya pasó.')
    elif fecha_hora < timezone.now() + timedelta(hours=1):
        errores.append('La cita debe programarse con al menos una hora de anticipación.')

    if fecha_hora.weekday() == DIA_CERRADO:
        errores.append('No atendemos los domingos. Elija de lunes a sábado.')
    if not HORA_APERTURA <= fecha_hora.hour < HORA_CIERRE:
        errores.append('El horario de atención es de 8:00 a.m. a 5:00 p.m.')
    if fecha_hora.minute not in (0, 30):
        errores.append('Las citas se programan en punto o y media (por ejemplo 9:00 o 9:30).')

    ocupada = Cita.objects.filter(servicio=servicio, fecha_hora=fecha_hora).exclude(estado='CANCELADA')
    if ocupada.exists():
        errores.append('Ese horario ya está reservado para este servicio. Elija otro.')

    if errores:
        return None, errores
    return fecha_hora, errores


@login_required
def agendar(request, servicio_id):
    servicio = get_object_or_404(Servicio, id=servicio_id, activo=True)
    mascotas = Mascota.objects.filter(propietario=request.user)

    if not mascotas.exists():
        messages.warning(request, 'Para agendar un servicio primero registre a su mascota.')
        return redirect('nueva_mascota')

    datos = {'mascota': '', 'fecha_hora': '', 'observaciones': ''}
    errores = []

    if request.method == 'POST':
        datos = {
            'mascota': request.POST.get('mascota', ''),
            'fecha_hora': request.POST.get('fecha_hora', ''),
            'observaciones': request.POST.get('observaciones', '').strip(),
        }
        elegida = mascotas.filter(id=datos['mascota']).first() if datos['mascota'].isdigit() else None
        fecha_hora, errores = validar_cita(servicio, elegida, datos['fecha_hora'])
        if not errores:
            errores.extend(errores_cita_en_carrito(request, servicio, datos['fecha_hora']))

        if not errores:
            carrito.agregar_cita(request, {'servicio_id': servicio.id, 'mascota_id': elegida.id, 'fecha_hora': datos['fecha_hora'], 'observaciones': datos['observaciones']})
            messages.success(request, 'La cita de su mascota se agregó al carrito. Se registrará al confirmar y pagar el pedido.')
            return redirect('ver_carrito')

    contexto = {'servicio': servicio, 'mascotas': mascotas, 'datos': datos, 'errores': errores}
    return render(request, 'app_agenda/agendar.html', contexto)


@login_required
def mis_citas(request):
    citas = Cita.objects.filter(cliente=request.user).select_related('servicio', 'mascota')
    return render(request, 'app_agenda/mis_citas.html', {'citas': citas})


@login_required
@require_POST
def cancelar_cita(request, id):
    cita = get_object_or_404(Cita, id=id, cliente=request.user)
    if cita.estado not in ESTADOS_CANCELABLES:
        messages.error(request, 'Esta cita ya no se puede cancelar.')
        return redirect('mis_citas')

    cita.estado = 'CANCELADA'
    cita.save(update_fields=['estado'])
    messages.info(request, 'La cita fue cancelada.')
    return redirect('mis_citas')
