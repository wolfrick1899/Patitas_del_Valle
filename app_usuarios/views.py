from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from .models import Mascota, Perfil
from .permisos import crear_roles
import logging
from django.core.mail import send_mail

logger = logging.getLogger(__name__)

CAMPOS_REGISTRO = ('username', 'first_name', 'last_name', 'email', 'telefono', 'direccion', 'barrio')
CAMPOS_MASCOTA = ('nombre', 'especie', 'raza', 'edad_anios')
EDAD_MAXIMA_MASCOTA = 40


def errores_de_usuario(nombre_usuario):
    if not nombre_usuario:
        return ['El nombre de usuario es obligatorio.']
    if len(nombre_usuario) > 150:
        return ['El nombre de usuario no puede superar los 150 caracteres.']
    if User.objects.filter(username__iexact=nombre_usuario).exists():
        return ['Ese nombre de usuario ya está en uso.']
    return []


def errores_de_correo(correo):
    dominio = correo.rpartition('@')[2]
    if '@' not in correo or '.' not in dominio:
        return ['El correo electrónico no es válido.']
    if User.objects.filter(email__iexact=correo).exists():
        return ['Ya existe una cuenta con ese correo electrónico.']
    return []


def errores_de_clave(clave, repetida):
    if clave != repetida:
        return ['Las contraseñas no coinciden.']
    try:
        validate_password(clave)
    except ValidationError as fallo:
        return list(fallo.messages)
    return []


def validar_registro(datos, password, password2):
    errores = errores_de_usuario(datos['username'])
    obligatorios = {'first_name': 'El nombre', 'last_name': 'El apellido', 'telefono': 'El teléfono', 'direccion': 'La dirección', 'barrio': 'El barrio'}
    for campo, etiqueta in obligatorios.items():
        if not datos[campo]:
            errores.append(f'{etiqueta} es obligatorio.')
    errores += errores_de_correo(datos['email'])
    if datos['telefono'] and not datos['telefono'].isdigit():
        errores.append('El teléfono debe contener solo números.')
    errores += errores_de_clave(password, password2)
    return errores


def registro(request):
    if request.user.is_authenticated:
        return redirect('inicio')

    datos = {}
    errores = []

    if request.method == 'POST':
        datos = {campo: request.POST.get(campo, '').strip() for campo in CAMPOS_REGISTRO}
        clave = request.POST.get('password', '')
        errores = validar_registro(datos, clave, request.POST.get('password2', ''))

        if not errores:
            nuevo = User.objects.create_user(
                username=datos['username'],
                email=datos['email'],
                password=clave,
                first_name=datos['first_name'],
                last_name=datos['last_name'],
            )
            Perfil.objects.create(
                usuario=nuevo,
                telefono=datos['telefono'],
                direccion=datos['direccion'],
                barrio=datos['barrio'],
            )
            rol_cliente, _ = crear_roles()
            nuevo.groups.add(rol_cliente)
            login(request, nuevo)
            messages.success(request, f'¡Bienvenido(a), {nuevo.first_name}! Su cuenta fue creada correctamente.')
            return redirect('inicio')

    return render(request, 'app_usuarios/registro.html', {'errores': errores, 'datos': datos})


def iniciar_sesion(request):
    if request.user.is_authenticated:
        return redirect('inicio')

    destino = request.POST.get('next') or request.GET.get('next', '')
    error = None

    if request.method == 'POST':
        persona = authenticate(
            request,
            username=request.POST.get('username', '').strip(),
            password=request.POST.get('password', ''),
        )
        if persona is None:
            error = 'Usuario o contraseña incorrectos.'
        else:
            login(request, persona)

            # Enviar aviso de inicio de sesion al cliente
            if persona.email:
                try:
                    nombre = persona.first_name or persona.username

                    send_mail(
                        subject='Has iniciado sesión en Patitas del Valle',
                        message=(
                            f'Hola {nombre},\n\n'
                            'Te informamos que has iniciado sesión correctamente '
                            'en Patitas del Valle.\n\n'
                            'Si no reconoces este acceso, te recomendamos cambiar '
                            'tu contraseña y comunicarte con nuestro equipo.\n\n'
                            'Este es un mensaje automático. Por favor, no respondas.'
                        ),
                        from_email=None,
                        recipient_list=[persona.email],
                        fail_silently=False,
                    )

                except Exception:
                    logger.exception(
                        'No se pudo enviar el aviso de inicio de sesión a %s',
                        persona.email
                    )

            messages.success(
                request,
                f'Hola de nuevo, {persona.first_name or persona.username}.'
            )

            return redirect('inicio')

    return render(request, 'app_usuarios/login.html', {'error': error, 'siguiente': destino})


@require_POST
def cerrar_sesion(request):
    logout(request)
    messages.info(request, 'Su sesión se cerró correctamente.')
    return redirect('inicio')


def errores_de_mascota(datos):
    errores = []
    if not datos['nombre']:
        errores.append('El nombre de la mascota es obligatorio.')
    if datos['especie'] not in dict(Mascota.ESPECIES):
        errores.append('Seleccione una especie válida.')
    edad = datos['edad_anios']
    if not edad.isdigit() or int(edad) > EDAD_MAXIMA_MASCOTA:
        errores.append('La edad debe ser un número entero entre 0 y 40.')
    return errores


@login_required
def perfil(request):
    datos_perfil, _ = Perfil.objects.get_or_create(usuario=request.user)
    mascotas = Mascota.objects.filter(propietario=request.user)
    return render(request, 'app_usuarios/perfil.html', {'perfil': datos_perfil, 'mascotas': mascotas})


@login_required
def nueva_mascota(request):
    datos = {}
    errores = []

    if request.method == 'POST':
        datos = {campo: request.POST.get(campo, '').strip() for campo in CAMPOS_MASCOTA}
        errores = errores_de_mascota(datos)

        if not errores:
            Mascota.objects.create(
                propietario=request.user,
                nombre=datos['nombre'],
                especie=datos['especie'],
                raza=datos['raza'],
                edad_anios=int(datos['edad_anios']),
            )
            messages.success(request, f"{datos['nombre']} fue registrado(a) correctamente.")
            return redirect('perfil')

    contexto = {'errores': errores, 'datos': datos, 'especies': Mascota.ESPECIES}
    return render(request, 'app_usuarios/mascota_form.html', contexto)


@login_required
def editar_mascota(request, id):
    mascota = Mascota.objects.get(id=id, propietario=request.user)

    datos = {
        'nombre': mascota.nombre,
        'especie': mascota.especie,
        'raza': mascota.raza,
        'edad_anios': mascota.edad_anios
    }

    errores = []

    if request.method == 'POST':
        datos = {campo: request.POST.get(campo, '').strip() for campo in CAMPOS_MASCOTA}
        errores = errores_de_mascota(datos)

        if not errores:
            mascota.nombre = datos['nombre']
            mascota.especie = datos['especie']
            mascota.raza = datos['raza']
            mascota.edad_anios = int(datos['edad_anios'])

            mascota.save()

            messages.success(request, 'Mascota actualizada correctamente.')
            return redirect('perfil')

    contexto = {
        'errores': errores,
        'datos': datos,
        'especies': Mascota.ESPECIES,
        'editar': True
    }

    return render(request, 'app_usuarios/mascota_form.html', contexto)