from decimal import Decimal

from app_catalogo.models import Producto

CLAVE_SESION = 'carrito'


def leer(request):
    return request.session.get(CLAVE_SESION, {})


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


def cantidad_total(request):
    return sum(leer(request).values())


def detallar(request):
    contenido = leer(request)
    productos = Producto.objects.filter(id__in=[int(clave) for clave in contenido])

    items = []
    total = Decimal('0')
    for producto in productos:
        cantidad = contenido[str(producto.id)]
        subtotal = producto.precio * cantidad
        items.append({'producto': producto, 'cantidad': cantidad, 'subtotal': subtotal})
        total += subtotal
    return items, total


def entero(valor, defecto=1):
    try:
        return int(valor)
    except (TypeError, ValueError):
        return defecto
