from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from app_usuarios.permisos import crear_roles, solo_administradores

from .models import Categoria, Producto, Servicio

CATEGORIAS_EJEMPLO = [
    ('Alimento', 'Concentrados y snacks para perros y gatos'),
    ('Juguetes', 'Diversión para todas las edades'),
    ('Accesorios', 'Collares, correas, camas y transportadoras'),
    ('Higiene', 'Shampoo, cepillos y cuidado diario'),
]

PRODUCTOS_EJEMPLO = [
    ('Concentrado adulto raza mediana 8 kg', 'Alimento', 135000, 25, 'Alimento completo y balanceado para perros adultos.'),
    ('Concentrado gatito 3 kg', 'Alimento', 78000, 18, 'Nutrición para el crecimiento de gatos hasta el año.'),
    ('Snacks dentales para perro', 'Alimento', 24000, 40, 'Ayudan a la limpieza dental mientras mastican.'),
    ('Pelota de caucho resistente', 'Juguetes', 15000, 60, 'Ideal para juego de buscar y morder.'),
    ('Rascador de cartón para gato', 'Juguetes', 32000, 3, 'Cuida los muebles y entretiene a su gato.'),
    ('Cuerda para morder', 'Juguetes', 12000, 0, 'Algodón trenzado para perros pequeños y medianos.'),
    ('Collar ajustable con placa', 'Accesorios', 28000, 35, 'Collar de nailon con espacio para datos de contacto.'),
    ('Correa retráctil 5 metros', 'Accesorios', 54000, 12, 'Libertad de movimiento con control en el paseo.'),
    ('Cama acolchada mediana', 'Accesorios', 98000, 4, 'Cama lavable, suave y antideslizante.'),
    ('Shampoo hipoalergénico 500 ml', 'Higiene', 36000, 22, 'Para pieles sensibles, uso en perros y gatos.'),
    ('Cepillo desenredante', 'Higiene', 21000, 30, 'Elimina nudos y pelo muerto sin lastimar.'),
    ('Arena sanitaria 10 kg', 'Higiene', 42000, 15, 'Alta absorción y control de olores.'),
]

SERVICIOS_EJEMPLO = [
    ('Baño y corte canino', 'PELUQUERIA', 65000, 90, 'Baño, secado, corte de pelo y de uñas.'),
    ('Baño higiénico para gatos', 'PELUQUERIA', 55000, 60, 'Baño suave y secado con manejo tranquilo.'),
    ('Consulta veterinaria general', 'VETERINARIA', 70000, 30, 'Revisión completa y orientación al propietario.'),
    ('Vacunación y desparasitación', 'VETERINARIA', 60000, 30, 'Aplicación según el esquema recomendado por el médico.'),
    ('Paseo de una hora', 'PASEO', 25000, 60, 'Paseo supervisado por zonas verdes cercanas.'),
]


def lista_productos(request):
    categoria_id = request.GET.get('categoria', '')
    busqueda = request.GET.get('q', '').strip()

    productos = Producto.objects.filter(disponible=True).select_related('categoria')
    if categoria_id.isdigit():
        productos = productos.filter(categoria_id=int(categoria_id))
    if busqueda:
        productos = productos.filter(nombre__icontains=busqueda)

    contexto = {
        'productos': productos,
        'categorias': Categoria.objects.all(),
        'categoria_id': categoria_id,
        'busqueda': busqueda,
    }
    return render(request, 'app_catalogo/productos.html', contexto)


def detalle_producto(request, id):
    producto = get_object_or_404(Producto, id=id, disponible=True)
    return render(request, 'app_catalogo/producto_detalle.html', {'producto': producto})


def lista_servicios(request):
    servicios = Servicio.objects.filter(activo=True)
    return render(request, 'app_catalogo/servicios.html', {'servicios': servicios})


def cargar_categorias():
    por_nombre = {}
    for nombre, descripcion in CATEGORIAS_EJEMPLO:
        por_nombre[nombre], _ = Categoria.objects.get_or_create(
            nombre=nombre, defaults={'descripcion': descripcion}
        )
    return por_nombre


def cargar_productos(categorias):
    for nombre, categoria, precio, stock, descripcion in PRODUCTOS_EJEMPLO:
        Producto.objects.get_or_create(
            nombre=nombre,
            defaults={
                'categoria': categorias[categoria],
                'precio': precio,
                'stock': stock,
                'descripcion': descripcion,
            },
        )


def cargar_servicios():
    for nombre, tipo, precio, duracion, descripcion in SERVICIOS_EJEMPLO:
        Servicio.objects.get_or_create(
            nombre=nombre,
            defaults={
                'tipo': tipo,
                'precio': precio,
                'duracion_minutos': duracion,
                'descripcion': descripcion,
            },
        )


@login_required
@solo_administradores
def inicializar(request):
    crear_roles()
    cargar_productos(cargar_categorias())
    cargar_servicios()
    messages.success(request, 'Datos de ejemplo cargados y roles creados correctamente.')
    return redirect('lista_productos')
