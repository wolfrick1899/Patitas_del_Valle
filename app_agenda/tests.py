from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from app_catalogo.models import Servicio
from app_usuarios.models import Mascota
from app_pedidos.models import Pedido, DetallePedido

from .models import Cita
from .views import validar_cita

CLAVE = 'ClaveSegura#2026'


def fecha_futura(dia_semana, hora=10, minuto=0):
    hoy = timezone.localtime()
    faltan = (dia_semana - hoy.weekday()) % 7 or 7
    return (hoy + timedelta(days=faltan)).replace(hour=hora, minute=minuto, second=0, microsecond=0)


def en_texto(fecha):
    return fecha.strftime('%Y-%m-%dT%H:%M')


class BaseAgenda(TestCase):
    def setUp(self):
        self.bano = Servicio.objects.create(nombre='Baño y corte', tipo='PELUQUERIA', precio=65000)
        self.paseo = Servicio.objects.create(nombre='Paseo', tipo='PASEO', precio=25000)
        self.marta = User.objects.create_user('marta', 'marta@correo.example', CLAVE)
        self.jorge = User.objects.create_user('jorge', 'jorge@correo.example', CLAVE)
        self.rocky = Mascota.objects.create(propietario=self.marta, nombre='Rocky', especie='PERRO')
        self.luna = Mascota.objects.create(propietario=self.jorge, nombre='Luna', especie='GATO')
        self.url = reverse('agendar', args=[self.bano.id])

    def solicitar(self, fecha_texto, mascota=None, servicio=None):
        servicio = servicio or self.bano
        return self.client.post(
            reverse('agendar', args=[servicio.id]),
            {'mascota': (mascota or self.rocky).id, 'fecha_hora': fecha_texto, 'observaciones': ''},
        )


class AgendarTests(BaseAgenda):
    def test_exige_sesion(self):
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse('login'), respuesta.url)

    def test_sin_mascotas_envia_a_registrar_una(self):
        Mascota.objects.filter(propietario=self.jorge).delete()
        self.client.force_login(self.jorge)
        self.assertRedirects(self.client.get(self.url), reverse('nueva_mascota'))

    def test_servicio_inactivo_da_404(self):
        self.paseo.activo = False
        self.paseo.save()
        self.client.force_login(self.marta)
        self.assertEqual(self.client.get(reverse('agendar', args=[self.paseo.id])).status_code, 404)

    def test_formulario_ofrece_solo_las_mascotas_propias(self):
        self.client.force_login(self.marta)
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, 'Rocky')
        self.assertNotContains(respuesta, 'Luna')

    def test_cita_se_agrega_al_carrito_y_se_registra_al_confirmar_pedido(self):
        self.client.force_login(self.marta)
        fecha = en_texto(fecha_futura(1))
        respuesta = self.solicitar(fecha)
        self.assertRedirects(respuesta, reverse('ver_carrito'))
        self.assertEqual(Cita.objects.count(), 0)
        self.assertContains(self.client.get(reverse('ver_carrito')), '$65.000')

        respuesta = self.client.post(reverse('confirmar_pedido'), {
            'direccion_entrega': 'Calle 10 # 20-30',
            'metodo_pago': 'CONTRAENTREGA',
            'notas': '',
        })
        pedido = Pedido.objects.get()
        cita = Cita.objects.get()
        detalle = DetallePedido.objects.get(pedido=pedido)
        self.assertRedirects(respuesta, reverse('detalle_pedido', args=[pedido.id]))
        self.assertEqual(pedido.total, 65000)
        self.assertEqual((cita.mascota, cita.servicio), (self.rocky, self.bano))
        self.assertEqual((detalle.servicio, detalle.cita, detalle.precio_unitario), (self.bano, cita, 65000))
        self.assertEqual(self.client.session.get('carrito_citas'), [])

    def test_cita_valida_se_agrega_al_carrito_sin_registrarse_aun(self):
        self.client.force_login(self.marta)
        respuesta = self.solicitar(en_texto(fecha_futura(1)))
        self.assertRedirects(respuesta, reverse('ver_carrito'))
        self.assertEqual(Cita.objects.count(), 0)
        self.assertEqual(len(self.client.session['carrito_citas']), 1)

    def test_sabado_a_media_manana_es_valido(self):
        self.client.force_login(self.marta)
        respuesta = self.solicitar(en_texto(fecha_futura(5, hora=11, minuto=30)))
        self.assertRedirects(respuesta, reverse('ver_carrito'))

    def test_domingo_rechazado(self):
        self.client.force_login(self.marta)
        respuesta = self.solicitar(en_texto(fecha_futura(6)))
        self.assertContains(respuesta, 'No atendemos los domingos.')
        self.assertEqual(Cita.objects.count(), 0)

    def test_antes_de_abrir_rechazado(self):
        self.client.force_login(self.marta)
        respuesta = self.solicitar(en_texto(fecha_futura(2, hora=7)))
        self.assertContains(respuesta, 'El horario de atención es de 8:00 a.m. a 5:00 p.m.')

    def test_a_las_cinco_ya_no_se_atiende(self):
        self.client.force_login(self.marta)
        respuesta = self.solicitar(en_texto(fecha_futura(2, hora=17)))
        self.assertContains(respuesta, 'El horario de atención es de 8:00 a.m. a 5:00 p.m.')

    def test_ultima_cita_a_las_cuatro_y_media(self):
        self.client.force_login(self.marta)
        respuesta = self.solicitar(en_texto(fecha_futura(2, hora=16, minuto=30)))
        self.assertRedirects(respuesta, reverse('ver_carrito'))

    def test_minutos_distintos_de_cero_o_treinta(self):
        self.client.force_login(self.marta)
        respuesta = self.solicitar(en_texto(fecha_futura(2, minuto=15)))
        self.assertContains(respuesta, 'en punto o y media')

    def test_fecha_pasada_rechazada(self):
        self.client.force_login(self.marta)
        ayer = timezone.localtime() - timedelta(days=1)
        self.assertContains(self.solicitar(en_texto(ayer)), 'al menos una hora de anticipación')

    def test_media_hora_de_anticipacion_no_alcanza(self):
        self.client.force_login(self.marta)
        pronto = timezone.localtime() + timedelta(minutes=30)
        self.assertContains(self.solicitar(en_texto(pronto)), 'al menos una hora de anticipación')

    def test_formato_invalido(self):
        self.client.force_login(self.marta)
        self.assertContains(self.solicitar('mañana a las tres'), 'Indique una fecha y hora válidas.')

    def test_el_formulario_conserva_lo_escrito_al_fallar(self):
        self.client.force_login(self.marta)
        respuesta = self.solicitar(en_texto(fecha_futura(6)))
        self.assertContains(respuesta, f'value="{en_texto(fecha_futura(6))}"')

    def test_no_se_puede_usar_la_mascota_de_otro_cliente(self):
        self.client.force_login(self.marta)
        respuesta = self.solicitar(en_texto(fecha_futura(1)), mascota=self.luna)
        self.assertContains(respuesta, 'Seleccione una de sus mascotas.')
        self.assertEqual(Cita.objects.count(), 0)


class CupoTests(BaseAgenda):
    def test_mismo_servicio_y_hora_no_se_agrega_dos_veces_al_carrito(self):
        fecha = en_texto(fecha_futura(3))
        self.client.force_login(self.marta)
        self.solicitar(fecha)
        respuesta = self.solicitar(fecha)
        self.assertContains(respuesta, 'Ese horario ya está en su carrito')
        self.assertEqual(Cita.objects.count(), 0)
        self.assertEqual(len(self.client.session['carrito_citas']), 1)

    def test_otro_servicio_a_la_misma_hora_si_se_permite(self):
        fecha = en_texto(fecha_futura(3))
        self.client.force_login(self.marta)
        self.solicitar(fecha)
        self.solicitar(fecha, servicio=self.paseo)
        self.assertEqual(len(self.client.session['carrito_citas']), 2)

    def test_cita_cancelada_libera_el_horario(self):
        fecha = fecha_futura(4)
        cita = Cita.objects.create(cliente=self.marta, mascota=self.rocky, servicio=self.bano, fecha_hora=fecha)
        self.client.force_login(self.marta)
        self.client.post(reverse('cancelar_cita', args=[cita.id]))

        self.client.force_login(self.jorge)
        respuesta = self.solicitar(en_texto(fecha), mascota=self.luna)
        self.assertRedirects(respuesta, reverse('ver_carrito'))
        self.assertEqual(Cita.objects.filter(estado='CANCELADA').count(), 1)


class ValidarCitaTests(BaseAgenda):
    def test_devuelve_fecha_y_lista_vacia_cuando_todo_esta_bien(self):
        fecha, errores = validar_cita(self.bano, self.rocky, en_texto(fecha_futura(1)))
        self.assertEqual(errores, [])
        self.assertEqual(timezone.localtime(fecha).hour, 10)

    def test_devuelve_none_cuando_hay_errores(self):
        fecha, errores = validar_cita(self.bano, None, en_texto(fecha_futura(6, hora=7, minuto=10)))
        self.assertIsNone(fecha)
        self.assertGreaterEqual(len(errores), 4)

    def test_texto_nulo_no_rompe(self):
        fecha, errores = validar_cita(self.bano, self.rocky, None)
        self.assertIsNone(fecha)
        self.assertEqual(errores, ['Indique una fecha y hora válidas.'])


class MisCitasYCancelacionTests(BaseAgenda):
    def crear_cita(self, cliente=None, mascota=None, estado='SOLICITADA', dia=1):
        return Cita.objects.create(
            cliente=cliente or self.marta,
            mascota=mascota or self.rocky,
            servicio=self.bano,
            fecha_hora=fecha_futura(dia),
            estado=estado,
        )

    def test_mis_citas_exige_sesion(self):
        self.assertEqual(self.client.get(reverse('mis_citas')).status_code, 302)

    def test_mis_citas_muestra_solo_las_propias(self):
        self.crear_cita()
        self.crear_cita(cliente=self.jorge, mascota=self.luna, dia=2)
        self.client.force_login(self.marta)
        respuesta = self.client.get(reverse('mis_citas'))
        self.assertContains(respuesta, 'Rocky')
        self.assertNotContains(respuesta, 'Luna')

    def test_sin_citas_muestra_aviso(self):
        self.client.force_login(self.marta)
        self.assertContains(self.client.get(reverse('mis_citas')), 'Aún no tiene citas.')

    def test_cancelar_cita_propia(self):
        cita = self.crear_cita()
        self.client.force_login(self.marta)
        self.assertRedirects(self.client.post(reverse('cancelar_cita', args=[cita.id])), reverse('mis_citas'))
        cita.refresh_from_db()
        self.assertEqual(cita.estado, 'CANCELADA')

    def test_cancelar_exige_post(self):
        cita = self.crear_cita()
        self.client.force_login(self.marta)
        self.assertEqual(self.client.get(reverse('cancelar_cita', args=[cita.id])).status_code, 405)

    def test_cancelar_cita_ajena_da_404(self):
        cita = self.crear_cita()
        self.client.force_login(self.jorge)
        self.assertEqual(self.client.post(reverse('cancelar_cita', args=[cita.id])).status_code, 404)
        cita.refresh_from_db()
        self.assertEqual(cita.estado, 'SOLICITADA')

    def test_cita_realizada_no_se_cancela(self):
        cita = self.crear_cita(estado='REALIZADA')
        self.client.force_login(self.marta)
        respuesta = self.client.post(reverse('cancelar_cita', args=[cita.id]), follow=True)
        self.assertContains(respuesta, 'Esta cita ya no se puede cancelar.')
        cita.refresh_from_db()
        self.assertEqual(cita.estado, 'REALIZADA')

    def test_cita_confirmada_si_se_cancela(self):
        cita = self.crear_cita(estado='CONFIRMADA')
        self.client.force_login(self.marta)
        self.client.post(reverse('cancelar_cita', args=[cita.id]))
        cita.refresh_from_db()
        self.assertEqual(cita.estado, 'CANCELADA')

    def test_solo_las_citas_activas_muestran_el_boton_cancelar(self):
        self.crear_cita(estado='CANCELADA')
        self.client.force_login(self.marta)
        self.assertNotContains(self.client.get(reverse('mis_citas')), 'Cancelar</button>')

    def test_representacion_en_texto(self):
        cita = self.crear_cita()
        self.assertIn('Baño y corte - Rocky - ', str(cita))

    def test_no_se_borra_un_servicio_con_citas(self):
        from django.db.models import ProtectedError

        self.crear_cita()
        with self.assertRaises(ProtectedError):
            self.bano.delete()

    def test_al_borrar_la_mascota_se_borran_sus_citas(self):
        self.crear_cita()
        self.rocky.delete()
        self.assertEqual(Cita.objects.count(), 0)

    def test_panel_de_citas_para_administradores(self):
        self.crear_cita()
        administrador = User.objects.create_superuser('root', 'root@correo.example', CLAVE)
        self.client.force_login(administrador)
        self.assertEqual(self.client.get('/admin/app_agenda/cita/').status_code, 200)
