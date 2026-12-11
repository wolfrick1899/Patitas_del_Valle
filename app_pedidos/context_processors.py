from .carrito import cantidad_total


def datos_carrito(request):
    return {'carrito_cantidad': cantidad_total(request)}
