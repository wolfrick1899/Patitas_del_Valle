from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from app_catalogo.models import Categoria, Producto
from app_usuarios.models import Perfil

from . import carrito
from .models import DetallePedido, Pedido

CLAVE = 'ClaveSegura#2026'


class BaseTienda(TestCase):
    def setUp(self):
        categoria = Categoria.objects.create(nombre='Alimento')
        self.concentrado = Producto.objects.create(nombre='Concentrado', categoria=categoria, precio=100000, stock=5)
        self.snack = Producto.objects.create(nombre='Snack', categoria=categoria, precio=20000, stock=2)
        self.ana = User.objects.create_user('ana', 'ana@correo.example', CLAVE)
        self.pedro = User.objects.create_user('pedro', 'pedro@correo.example', CLAVE)

    def agregar(self, producto, cantidad=1):
        return self.client.post(reverse('agregar_al_carrito', args=[producto.id]), {'cantidad': cantidad})

    def en_sesion(self):
        return self.client.session.get('carrito')


class CarritoTests(BaseTienda):
    def test_agregar_guarda_en_la_sesion(self):
        self.agregar(self.concentrado, 2)
        self.assertEqual(self.en_sesion(), {str(self.concentrado.id): 2})

    def test_agregar_lleva_al_carrito(self):
        self.assertRedirects(self.agregar(self.snack), reverse('ver_carrito'))

    def test_no_se_supera_el_inventario(self):
        respuesta = self.agregar(self.snack, 3)
        self.assertRedirects(respuesta, reverse('detalle_producto', args=[self.snack.id]))
        self.assertIsNone(self.en_sesion())

    def test_el_aviso_indica_cuantas_unidades_quedan(self):
        respuesta = self.client.post(
            reverse('agregar_al_carrito', args=[self.snack.id]), {'cantidad': 9}, follow=True
        )
        self.assertContains(respuesta, 'Puede agregar hasta 2 unidad(es) más.')

    def test_sumas_sucesivas_respetan_el_inventario(self):
        self.agregar(self.snack, 2)
        self.agregar(self.snack, 1)
        self.assertEqual(self.en_sesion(), {str(self.snack.id): 2})

    def test_agregar_exige_post(self):
        self.assertEqual(self.client.get(reverse('agregar_al_carrito', args=[self.snack.id])).status_code, 405)

    def test_cantidad_invalida_vacia_cero_o_negativa_se_rechaza(self):
        for valor in ('abc', '', '0', '-5'):
            self.agregar(self.snack, valor)
            self.assertEqual(self.en_sesion(), {})

    def test_producto_oculto_no_se_agrega(self):
        self.snack.disponible = False
        self.snack.save()
        self.assertEqual(self.agregar(self.snack).status_code, 404)

    def test_producto_inexistente_da_404(self):
        respuesta = self.client.post(reverse('agregar_al_carrito', args=[9999]), {'cantidad': 1})
        self.assertEqual(respuesta.status_code, 404)

    def test_actualizar_cantidad(self):
        self.agregar(self.concentrado, 1)
        self.client.post(reverse('actualizar_carrito', args=[self.concentrado.id]), {'cantidad': 4})
        self.assertEqual(self.en_sesion()[str(self.concentrado.id)], 4)

    def test_actualizar_por_encima_del_inventario_no_cambia_nada(self):
        self.agregar(self.concentrado, 1)
        self.client.post(reverse('actualizar_carrito', args=[self.concentrado.id]), {'cantidad': 50})
        self.assertEqual(self.en_sesion()[str(self.concentrado.id)], 1)

    def test_actualizar_a_cero_rechaza_y_conserva_el_producto(self):
        self.agregar(self.concentrado, 2)
        self.client.post(reverse('actualizar_carrito', args=[self.concentrado.id]), {'cantidad': 0})
        self.assertEqual(self.en_sesion(), {str(self.concentrado.id): 2})

    def test_agregar_rechaza_cantidad_vacia_negativa_y_cero(self):
        for valor in ('', '-2', '0'):
            respuesta = self.client.post(reverse('agregar_al_carrito', args=[self.concentrado.id]), {'cantidad': valor})
            self.assertRedirects(respuesta, reverse('detalle_producto', args=[self.concentrado.id]))
            self.assertEqual(self.en_sesion(), {})

    def test_quitar_producto(self):
        self.agregar(self.concentrado, 1)
        self.agregar(self.snack, 1)
        self.client.post(reverse('quitar_del_carrito', args=[self.concentrado.id]))
        self.assertEqual(self.en_sesion(), {str(self.snack.id): 1})

    def test_quitar_producto_que_no_estaba_no_falla(self):
        respuesta = self.client.post(reverse('quitar_del_carrito', args=[self.snack.id]))
        self.assertRedirects(respuesta, reverse('ver_carrito'))

    def test_vaciar(self):
        self.agregar(self.concentrado, 2)
        self.client.post(reverse('vaciar_carrito'))
        self.assertEqual(self.en_sesion(), {})

    def test_acciones_que_modifican_exigen_post(self):
        for nombre, argumentos in (
            ('actualizar_carrito', [self.snack.id]),
            ('quitar_del_carrito', [self.snack.id]),
            ('vaciar_carrito', []),
        ):
            self.assertEqual(self.client.get(reverse(nombre, args=argumentos)).status_code, 405, nombre)

    def test_pagina_del_carrito_calcula_el_total(self):
        self.agregar(self.concentrado, 2)
        self.agregar(self.snack, 1)
        respuesta = self.client.get(reverse('ver_carrito'))
        self.assertContains(respuesta, '$220.000')
        self.assertContains(respuesta, 'Artículos y citas en el carrito: 3')

    def test_carrito_vacio_muestra_aviso(self):
        self.assertContains(self.client.get(reverse('ver_carrito')), 'Su carrito está vacío.')

    def test_contador_del_menu(self):
        self.agregar(self.concentrado, 2)
        self.agregar(self.snack, 1)
        self.assertEqual(self.client.get(reverse('inicio')).context['carrito_cantidad'], 3)

    def test_el_precio_no_se_guarda_en_la_sesion(self):
        self.agregar(self.concentrado, 1)
        self.concentrado.precio = 150000
        self.concentrado.save()
        self.assertContains(self.client.get(reverse('ver_carrito')), '$150.000')

    def test_el_carrito_funciona_sin_iniciar_sesion(self):
        self.assertRedirects(self.agregar(self.concentrado), reverse('ver_carrito'))


class FuncionesDelCarritoTests(BaseTienda):
    def test_entero_con_valores_raros(self):
        self.assertEqual(carrito.entero('7'), 7)
        self.assertEqual(carrito.entero('x'), 1)
        self.assertEqual(carrito.entero(None, 5), 5)

    def test_detallar_devuelve_items_y_total(self):
        self.agregar(self.concentrado, 2)
        self.agregar(self.snack, 1)
        solicitud = self.client.get(reverse('ver_carrito')).wsgi_request
        items, total = carrito.detallar(solicitud)
        self.assertEqual(len(items), 2)
        self.assertEqual(total, 220000)


class ConfirmarPedidoTests(BaseTienda):
    ENTREGA = {'direccion_entrega': 'Carrera 100 # 14-20', 'metodo_pago': 'CONTRAENTREGA', 'notas': 'Portería'}

    def confirmar(self, **cambios):
        return self.client.post(reverse('confirmar_pedido'), {**self.ENTREGA, **cambios})

    def test_exige_sesion(self):
        respuesta = self.client.get(reverse('confirmar_pedido'))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse('login'), respuesta.url)

    def test_carrito_vacio_no_se_confirma(self):
        self.client.force_login(self.ana)
        self.assertRedirects(self.client.get(reverse('confirmar_pedido')), reverse('lista_productos'))

    def test_la_direccion_del_perfil_se_sugiere(self):
        Perfil.objects.create(usuario=self.ana, direccion='Calle 9 # 3-15')
        self.client.force_login(self.ana)
        self.agregar(self.snack)
        self.assertContains(self.client.get(reverse('confirmar_pedido')), 'value="Calle 9 # 3-15"')

    def test_pedido_exitoso(self):
        self.client.force_login(self.ana)
        self.agregar(self.concentrado, 2)
        self.agregar(self.snack, 1)

        respuesta = self.confirmar()

        pedido = Pedido.objects.get()
        self.assertRedirects(respuesta, reverse('detalle_pedido', args=[pedido.id]))
        self.assertEqual(pedido.cliente, self.ana)
        self.assertEqual(pedido.total, 220000)
        self.assertEqual(pedido.estado, 'PENDIENTE')
        self.assertEqual(pedido.notas, 'Portería')
        self.assertEqual(pedido.detalles.count(), 2)

    def test_el_pedido_descuenta_inventario_y_vacia_el_carrito(self):
        self.client.force_login(self.ana)
        self.agregar(self.concentrado, 2)
        self.agregar(self.snack, 1)
        self.confirmar()

        self.concentrado.refresh_from_db()
        self.snack.refresh_from_db()
        self.assertEqual((self.concentrado.stock, self.snack.stock), (3, 1))
        self.assertEqual(self.en_sesion(), {})

    def test_el_detalle_copia_nombre_y_precio(self):
        self.client.force_login(self.ana)
        self.agregar(self.concentrado, 1)
        self.confirmar()

        self.concentrado.nombre = 'Nombre nuevo'
        self.concentrado.precio = 999999
        self.concentrado.save()

        detalle = DetallePedido.objects.get()
        self.assertEqual(detalle.nombre_producto, 'Concentrado')
        self.assertEqual(detalle.precio_unitario, 100000)
        self.assertEqual(detalle.subtotal, 100000)

    def test_direccion_obligatoria(self):
        self.client.force_login(self.ana)
        self.agregar(self.concentrado)
        respuesta = self.confirmar(direccion_entrega='')
        self.assertContains(respuesta, 'La dirección de entrega es obligatoria.')
        self.assertEqual(Pedido.objects.count(), 0)
        self.assertEqual(self.en_sesion(), {str(self.concentrado.id): 1})

    def test_metodo_de_pago_manipulado(self):
        self.client.force_login(self.ana)
        self.agregar(self.concentrado)
        respuesta = self.confirmar(metodo_pago='BITCOIN')
        self.assertContains(respuesta, 'Seleccione un método de pago válido.')
        self.assertEqual(Pedido.objects.count(), 0)

    def test_si_el_stock_bajo_no_se_crea_el_pedido(self):
        self.client.force_login(self.ana)
        self.agregar(self.snack, 2)
        self.snack.stock = 1
        self.snack.save()

        respuesta = self.confirmar()

        self.assertContains(respuesta, 'Solo quedan 1 unidad(es)')
        self.assertEqual(Pedido.objects.count(), 0)
        self.snack.refresh_from_db()
        self.assertEqual(self.snack.stock, 1)

    def test_producto_ocultado_durante_la_compra(self):
        self.client.force_login(self.ana)
        self.agregar(self.snack)
        self.snack.disponible = False
        self.snack.save()
        respuesta = self.confirmar()
        self.assertContains(respuesta, 'ya no está disponible.')
        self.assertEqual(Pedido.objects.count(), 0)

    def test_si_algo_falla_no_se_guarda_nada(self):
        from unittest import mock

        self.client.force_login(self.ana)
        self.agregar(self.concentrado, 1)
        with mock.patch('app_pedidos.views.DetallePedido.objects.create', side_effect=RuntimeError('fallo')):
            with self.assertRaises(RuntimeError):
                self.confirmar()
        self.assertEqual(Pedido.objects.count(), 0)
        self.concentrado.refresh_from_db()
        self.assertEqual(self.concentrado.stock, 5)


class ConsultaDePedidosTests(BaseTienda):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.ana)
        self.agregar(self.concentrado)
        self.client.post(
            reverse('confirmar_pedido'),
            {'direccion_entrega': 'Calle 1 # 2-3', 'metodo_pago': 'TRANSFERENCIA', 'notas': ''},
        )
        self.pedido = Pedido.objects.get()

    def test_mis_pedidos_lista_los_propios(self):
        respuesta = self.client.get(reverse('mis_pedidos'))
        self.assertContains(respuesta, f'#{self.pedido.id}')

    def test_mis_pedidos_no_muestra_los_ajenos(self):
        self.client.force_login(self.pedro)
        self.assertContains(self.client.get(reverse('mis_pedidos')), 'Aún no tiene pedidos')

    def test_mis_pedidos_exige_sesion(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse('mis_pedidos')).status_code, 302)

    def test_comprobante_del_dueno(self):
        respuesta = self.client.get(reverse('detalle_pedido', args=[self.pedido.id]))
        self.assertContains(respuesta, 'Transferencia bancaria')
        self.assertContains(respuesta, 'Calle 1 # 2-3')

    def test_otro_cliente_recibe_404(self):
        self.client.force_login(self.pedro)
        self.assertEqual(self.client.get(reverse('detalle_pedido', args=[self.pedido.id])).status_code, 404)

    def test_el_administrador_puede_ver_cualquier_pedido(self):
        administrador = User.objects.create_superuser('root', 'root@correo.example', CLAVE)
        self.client.force_login(administrador)
        self.assertEqual(self.client.get(reverse('detalle_pedido', args=[self.pedido.id])).status_code, 200)

    def test_no_se_borra_un_cliente_con_pedidos(self):
        from django.db.models import ProtectedError

        with self.assertRaises(ProtectedError):
            self.ana.delete()

    def test_representaciones_en_texto(self):
        self.assertEqual(str(self.pedido), f'Pedido #{self.pedido.id} de ana')
        self.assertEqual(str(self.pedido.detalles.get()), '1 x Concentrado')

    def test_panel_de_pedidos_para_administradores(self):
        administrador = User.objects.create_superuser('root', 'root@correo.example', CLAVE)
        self.client.force_login(administrador)
        self.assertEqual(self.client.get('/admin/app_pedidos/pedido/').status_code, 200)
        self.assertEqual(self.client.get(f'/admin/app_pedidos/pedido/{self.pedido.id}/change/').status_code, 200)
