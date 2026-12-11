from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from app_catalogo.models import Producto
from app_usuarios.models import Perfil
from app_usuarios.permisos import es_administrador

from . import carrito
from .models import DetallePedido, Pedido


def ver_carrito(request):
    items, total = carrito.detallar(request)
    return render(request, 'app_pedidos/carrito.html', {'items': items, 'total': total})


@require_POST
def agregar_al_carrito(request, id):
    producto = get_object_or_404(Producto, id=id, disponible=True)
    cantidad = max(1, carrito.entero(request.POST.get('cantidad'), 1))
    acumulado = carrito.cantidad_de(request, producto.id)

    if acumulado + cantidad > producto.stock:
        restantes = max(0, producto.stock - acumulado)
        messages.error(
            request,
            f'No hay suficiente inventario de «{producto.nombre}». Puede agregar hasta {restantes} unidad(es) más.',
        )
        return redirect('detalle_producto', id=producto.id)

    carrito.agregar(request, producto.id, cantidad)
    messages.success(request, f'«{producto.nombre}» se agregó al carrito.')
    return redirect('ver_carrito')


@require_POST
def actualizar_carrito(request, id):
    producto = get_object_or_404(Producto, id=id)
    cantidad = carrito.entero(request.POST.get('cantidad'), 1)

    if cantidad > producto.stock:
        messages.error(request, f'Solo hay {producto.stock} unidad(es) de «{producto.nombre}».')
    else:
        carrito.fijar(request, producto.id, cantidad)
        messages.info(request, 'Carrito actualizado.')
    return redirect('ver_carrito')


@require_POST
def quitar_del_carrito(request, id):
    carrito.quitar(request, id)
    messages.info(request, 'Producto retirado del carrito.')
    return redirect('ver_carrito')


@require_POST
def vaciar_carrito(request):
    carrito.vaciar(request)
    messages.info(request, 'Su carrito quedó vacío.')
    return redirect('ver_carrito')


def datos_iniciales_de_entrega(usuario):
    perfil = Perfil.objects.filter(usuario=usuario).first()
    return {
        'direccion_entrega': perfil.direccion if perfil else '',
        'metodo_pago': 'CONTRAENTREGA',
        'notas': '',
    }


def datos_enviados_de_entrega(post):
    return {
        'direccion_entrega': post.get('direccion_entrega', '').strip(),
        'metodo_pago': post.get('metodo_pago', ''),
        'notas': post.get('notas', '').strip(),
    }


def errores_de_pedido(datos, items):
    errores = []
    if not datos['direccion_entrega']:
        errores.append('La dirección de entrega es obligatoria.')
    if datos['metodo_pago'] not in dict(Pedido.METODOS_PAGO):
        errores.append('Seleccione un método de pago válido.')
    for item in items:
        producto = item['producto']
        if not producto.disponible:
            errores.append(f'«{producto.nombre}» ya no está disponible.')
        elif item['cantidad'] > producto.stock:
            errores.append(f'Solo quedan {producto.stock} unidad(es) de «{producto.nombre}».')
    return errores


def registrar_pedido(usuario, datos, items, total):
    with transaction.atomic():
        pedido = Pedido.objects.create(
            cliente=usuario,
            direccion_entrega=datos['direccion_entrega'],
            metodo_pago=datos['metodo_pago'],
            notas=datos['notas'],
            total=total,
        )
        for item in items:
            producto = item['producto']
            DetallePedido.objects.create(
                pedido=pedido,
                producto=producto,
                nombre_producto=producto.nombre,
                precio_unitario=producto.precio,
                cantidad=item['cantidad'],
            )
            producto.stock -= item['cantidad']
            producto.save(update_fields=['stock'])
    return pedido


@login_required
def confirmar_pedido(request):
    items, total = carrito.detallar(request)
    if not items:
        messages.warning(request, 'Su carrito está vacío. Agregue productos antes de confirmar.')
        return redirect('lista_productos')

    datos = datos_iniciales_de_entrega(request.user)
    errores = []

    if request.method == 'POST':
        datos = datos_enviados_de_entrega(request.POST)
        errores = errores_de_pedido(datos, items)
        if not errores:
            pedido = registrar_pedido(request.user, datos, items, total)
            carrito.vaciar(request)
            messages.success(request, f'¡Gracias por su compra! Su pedido #{pedido.id} fue registrado.')
            return redirect('detalle_pedido', id=pedido.id)

    contexto = {
        'items': items,
        'total': total,
        'datos': datos,
        'errores': errores,
        'metodos_pago': Pedido.METODOS_PAGO,
    }
    return render(request, 'app_pedidos/confirmar.html', contexto)


@login_required
def mis_pedidos(request):
    pedidos = Pedido.objects.filter(cliente=request.user)
    return render(request, 'app_pedidos/mis_pedidos.html', {'pedidos': pedidos})


@login_required
def detalle_pedido(request, id):
    filtros = {'id': id}
    if not es_administrador(request.user):
        filtros['cliente'] = request.user
    pedido = get_object_or_404(Pedido, **filtros)
    return render(request, 'app_pedidos/pedido_detalle.html', {'pedido': pedido})
