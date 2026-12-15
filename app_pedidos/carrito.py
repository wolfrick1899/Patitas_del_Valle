from decimal import Decimal

from app_catalogo.models import Producto

CLAVE_SESION = 'carrito'
CLAVE_CITAS = 'carrito_citas'


def leer(request):
    return request.session.get(CLAVE_SESION, {})

def leer_citas(request):
    return request.session.get(CLAVE_CITAS, [])

def agregar_cita(request, datos):
    citas = leer_citas(request)
    citas.append(datos)
    request.session[CLAVE_CITAS] = citas
    request.session.modified = True

def quitar_cita(request, indice):
    citas = leer_citas(request)
    if 0 <= indice < len(citas):
        citas.pop(indice)
    request.session[CLAVE_CITAS] = citas
    request.session.modified = True


def guardar(request, contenido):
    request.session[CLAVE_SESION] = contenido
    request.session.modified = True


def cantidad_de(request, producto_id):
    return leer(request).get(str(producto_id), 0)


def agregar(request, producto_id, cantidad=1):
    contenido = leer(request)
    clave = str(producto_id)
    contenido[clave] = contenido.get(clave, 0) + cantidad
    guardar(request, contenido)


def fijar(request, producto_id, cantidad):
    contenido = leer(request)
    clave = str(producto_id)
    if cantidad > 0:
        contenido[clave] = cantidad
    else:
        contenido.pop(clave, None)
    guardar(request, contenido)


def quitar(request, producto_id):
    fijar(request, producto_id, 0)


def vaciar(request):
    guardar(request, {})
    request.session[CLAVE_CITAS] = []
    request.session.modified = True


def cantidad_total(request):
    total = 0
    for valor in leer(request).values():
        try:
            total += max(0, int(valor))
        except (TypeError, ValueError):
            continue
    return total + len(leer_citas(request))


def detallar(request):
    contenido = leer(request)
    ids_validos = []
    for clave, valor in contenido.items():
        if not str(clave).isdigit():
            continue
        try:
            if int(valor) > 0:
                ids_validos.append(int(clave))
        except (TypeError, ValueError):
            continue
    productos = Producto.objects.filter(id__in=ids_validos)

    items = []
    total = Decimal('0')
    for producto in productos:
        try:
            cantidad = int(contenido.get(str(producto.id), 0))
        except (TypeError, ValueError):
            continue
        if cantidad <= 0:
            continue
        subtotal = producto.precio * cantidad
        items.append({'producto': producto, 'cantidad': cantidad, 'subtotal': subtotal})
        total += subtotal
    from app_catalogo.models import Servicio
    from app_usuarios.models import Mascota
    from datetime import datetime
    for indice, reserva in enumerate(leer_citas(request)):
        servicio = Servicio.objects.filter(id=reserva.get('servicio_id'), activo=True).first()
        mascota = Mascota.objects.filter(id=reserva.get('mascota_id'), propietario=request.user).first() if request.user.is_authenticated else None
        if servicio and mascota:
            subtotal = servicio.precio
            try:
                fecha_mostrar = datetime.strptime(reserva.get('fecha_hora', ''), '%Y-%m-%dT%H:%M')
            except (TypeError, ValueError):
                continue
            items.append({'tipo': 'cita', 'indice': indice, 'servicio': servicio, 'mascota': mascota, 'fecha_hora': reserva.get('fecha_hora'), 'fecha_display': fecha_mostrar, 'observaciones': reserva.get('observaciones', ''), 'cantidad': 1, 'subtotal': subtotal})
            total += subtotal
    return items, total


def entero(valor, defecto=1):
    try:
        return int(valor)
    except (TypeError, ValueError):
        return defecto
