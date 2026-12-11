from functools import wraps

from django.contrib import messages
from django.contrib.auth.models import Group, Permission
from django.shortcuts import redirect

ROL_CLIENTE = 'Cliente'
ROL_ADMINISTRADOR = 'Administrador'

APPS_DEL_NEGOCIO = ('app_usuarios', 'app_catalogo', 'app_pedidos', 'app_agenda')


def crear_roles():
    cliente, _ = Group.objects.get_or_create(name=ROL_CLIENTE)
    administrador, _ = Group.objects.get_or_create(name=ROL_ADMINISTRADOR)
    permisos_negocio = Permission.objects.filter(content_type__app_label__in=APPS_DEL_NEGOCIO)
    administrador.permissions.set(permisos_negocio)
    return cliente, administrador


def es_administrador(usuario):
    if not usuario.is_authenticated:
        return False
    return usuario.is_superuser or usuario.groups.filter(name=ROL_ADMINISTRADOR).exists()


def solo_administradores(vista):
    @wraps(vista)
    def vista_protegida(request, *args, **kwargs):
        if es_administrador(request.user):
            return vista(request, *args, **kwargs)
        messages.error(request, 'Esta sección es solo para administradores.')
        return redirect('inicio')

    return vista_protegida
