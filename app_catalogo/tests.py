from django.contrib.auth.models import User
from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse

from app_usuarios.permisos import crear_roles

from .admin import ProductoAdmin
from .models import Categoria, Producto, Servicio

CLAVE = 'ClaveSegura#2026'


class CatalogoBase(TestCase):
    def setUp(self):
        self.comida = Categoria.objects.create(nombre='Alimento')
        self.juegos = Categoria.objects.create(nombre='Juguetes')
        self.concentrado = Producto.objects.create(nombre='Concentrado adulto', categoria=self.comida, precio=100000, stock=10)
        self.pelota = Producto.objects.create(nombre='Pelota de caucho', categoria=self.juegos, precio=15000, stock=5)
        self.oculto = Producto.objects.create(nombre='Producto oculto', categoria=self.juegos, precio=9000, stock=5, disponible=False)


class ListadoTests(CatalogoBase):
    def test_solo_aparecen_productos_disponibles(self):
        respuesta = self.client.get(reverse('lista_productos'))
        self.assertContains(respuesta, 'Concentrado adulto')
        self.assertContains(respuesta, 'Pelota de caucho')
        self.assertNotContains(respuesta, 'Producto oculto')

    def test_filtro_por_categoria(self):
        respuesta = self.client.get(reverse('lista_productos'), {'categoria': self.juegos.id})
        self.assertContains(respuesta, 'Pelota de caucho')
        self.assertNotContains(respuesta, 'Concentrado adulto')

    def test_la_categoria_elegida_queda_seleccionada(self):
        respuesta = self.client.get(reverse('lista_productos'), {'categoria': self.juegos.id})
        self.assertContains(respuesta, f'value="{self.juegos.id}" selected')

    def test_categoria_no_numerica_se_ignora(self):
        respuesta = self.client.get(reverse('lista_productos'), {'categoria': 'abc'})
        self.assertContains(respuesta, 'Concentrado adulto')
        self.assertContains(respuesta, 'Pelota de caucho')

    def test_busqueda_sin_distinguir_mayusculas(self):
        respuesta = self.client.get(reverse('lista_productos'), {'q': 'CONCENTR'})
        self.assertContains(respuesta, 'Concentrado adulto')
        self.assertNotContains(respuesta, 'Pelota de caucho')

    def test_busqueda_y_categoria_se_combinan(self):
        respuesta = self.client.get(reverse('lista_productos'), {'q': 'pelota', 'categoria': self.comida.id})
        self.assertContains(respuesta, 'No encontramos productos con esos criterios.')

    def test_precio_con_separador_de_miles(self):
        self.assertContains(self.client.get(reverse('lista_productos')), '$100.000')

    def test_producto_sin_unidades_se_muestra_agotado(self):
        Producto.objects.create(nombre='Cuerda', categoria=self.juegos, precio=12000, stock=0)
        self.assertContains(self.client.get(reverse('lista_productos')), 'Agotado')


class DetalleTests(CatalogoBase):
    def test_detalle_existente(self):
        respuesta = self.client.get(reverse('detalle_producto', args=[self.concentrado.id]))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Unidades disponibles: 10')

    def test_detalle_inexistente_da_404(self):
        self.assertEqual(self.client.get(reverse('detalle_producto', args=[9999])).status_code, 404)

    def test_detalle_de_producto_oculto_da_404(self):
        self.assertEqual(self.client.get(reverse('detalle_producto', args=[self.oculto.id])).status_code, 404)

    def test_producto_agotado_no_ofrece_agregar_al_carrito(self):
        self.pelota.stock = 0
        self.pelota.save()
        respuesta = self.client.get(reverse('detalle_producto', args=[self.pelota.id]))
        self.assertContains(respuesta, 'Producto agotado por el momento.')
        self.assertNotContains(respuesta, 'Agregar al carrito')

    def test_pocas_unidades_muestran_advertencia(self):
        self.pelota.stock = 3
        self.pelota.save()
        respuesta = self.client.get(reverse('detalle_producto', args=[self.pelota.id]))
        self.assertContains(respuesta, '¡Quedan pocas unidades!')

    def test_con_inventario_suficiente_no_hay_advertencia(self):
        respuesta = self.client.get(reverse('detalle_producto', args=[self.concentrado.id]))
        self.assertNotContains(respuesta, '¡Quedan pocas unidades!')


class ServiciosYPortadaTests(CatalogoBase):
    def test_lista_de_servicios_solo_activos(self):
        Servicio.objects.create(nombre='Baño completo', tipo='PELUQUERIA', precio=60000)
        Servicio.objects.create(nombre='Servicio retirado', tipo='PASEO', precio=20000, activo=False)
        respuesta = self.client.get(reverse('lista_servicios'))
        self.assertContains(respuesta, 'Baño completo')
        self.assertNotContains(respuesta, 'Servicio retirado')

    def test_portada_destaca_solo_productos_con_inventario(self):
        Producto.objects.create(nombre='Sin existencias', categoria=self.comida, precio=5000, stock=0)
        respuesta = self.client.get(reverse('inicio'))
        self.assertContains(respuesta, 'Concentrado adulto')
        self.assertNotContains(respuesta, 'Sin existencias')

    def test_portada_sin_datos_muestra_avisos(self):
        Producto.objects.all().delete()
        respuesta = self.client.get(reverse('inicio'))
        self.assertContains(respuesta, 'Aún no hay productos cargados.')
        self.assertContains(respuesta, 'Aún no hay servicios cargados.')

    def test_portada_limita_a_cuatro_destacados(self):
        for numero in range(8):
            Producto.objects.create(nombre=f'Extra {numero}', categoria=self.comida, precio=1000, stock=5)
        self.assertEqual(len(self.client.get(reverse('inicio')).context['destacados']), 4)


class ModelosTests(CatalogoBase):
    def test_no_se_borra_una_categoria_con_productos(self):
        with self.assertRaises(ProtectedError):
            self.comida.delete()

    def test_nombre_de_categoria_es_unico(self):
        from django.db import IntegrityError, transaction

        with self.assertRaises(IntegrityError), transaction.atomic():
            Categoria.objects.create(nombre='Alimento')

    def test_representaciones_en_texto(self):
        servicio = Servicio.objects.create(nombre='Paseo corto', tipo='PASEO', precio=20000)
        self.assertEqual(str(servicio), 'Paseo corto (Paseo)')
        self.assertEqual(str(self.comida), 'Alimento')
        self.assertEqual(str(self.concentrado), 'Concentrado adulto')

    def test_productos_ordenados_por_nombre(self):
        nombres = list(Producto.objects.values_list('nombre', flat=True))
        self.assertEqual(nombres, sorted(nombres))


class InicializarTests(TestCase):
    def test_cargar_datos_dos_veces_no_duplica(self):
        administrador = User.objects.create_superuser('root', 'root@correo.example', CLAVE)
        self.client.force_login(administrador)

        self.client.get(reverse('inicializar'))
        self.client.get(reverse('inicializar'))

        self.assertEqual(Categoria.objects.count(), 4)
        self.assertEqual(Producto.objects.count(), 12)
        self.assertEqual(Servicio.objects.count(), 5)

    def test_carga_crea_los_roles(self):
        administrador = User.objects.create_superuser('root', 'root@correo.example', CLAVE)
        self.client.force_login(administrador)
        self.client.get(reverse('inicializar'))
        from django.contrib.auth.models import Group

        self.assertEqual(Group.objects.count(), 2)

    def test_visitante_anonimo_va_al_login(self):
        respuesta = self.client.get(reverse('inicializar'))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse('login'), respuesta.url)

    def test_el_menu_de_administracion_solo_lo_ven_administradores(self):
        _, rol_admin = crear_roles()
        gestor = User.objects.create_user('gestor', 'g@correo.example', CLAVE, is_staff=True)
        gestor.groups.add(rol_admin)
        cliente = User.objects.create_user('cliente', 'c@correo.example', CLAVE)

        self.client.force_login(cliente)
        self.assertNotContains(self.client.get(reverse('inicio')), 'Cargar datos de ejemplo')
        self.client.force_login(gestor)
        self.assertContains(self.client.get(reverse('inicio')), 'Cargar datos de ejemplo')


class AdminInventarioTests(CatalogoBase):
    def setUp(self):
        super().setUp()
        self.vista_admin = ProductoAdmin(Producto, None)

    def test_alerta_de_agotado(self):
        self.pelota.stock = 0
        self.assertIn('Agotado', self.vista_admin.alerta_stock(self.pelota))

    def test_alerta_de_bajo_stock(self):
        self.pelota.stock = 4
        self.assertIn('¡Bajo stock! (4)', self.vista_admin.alerta_stock(self.pelota))

    def test_inventario_suficiente(self):
        self.assertEqual(self.vista_admin.alerta_stock(self.concentrado), 'Suficiente')

    def test_el_limite_de_bajo_stock_es_cinco(self):
        self.pelota.stock = 5
        self.assertEqual(self.vista_admin.alerta_stock(self.pelota), 'Suficiente')
