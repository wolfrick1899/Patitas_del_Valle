from django.contrib.auth.models import Group, Permission, User
from django.test import TestCase
from django.urls import reverse

from .models import Mascota, Perfil
from .permisos import ROL_ADMINISTRADOR, ROL_CLIENTE, crear_roles, es_administrador, solo_administradores

CLAVE = 'ClaveSegura#2026'

FORMULARIO_REGISTRO = {
    'first_name': 'Camila',
    'last_name': 'Ríos',
    'username': 'camila',
    'email': 'camila@correo.example',
    'telefono': '3109876543',
    'barrio': 'Granada',
    'direccion': 'Avenida 6N # 25-10',
    'password': CLAVE,
    'password2': CLAVE,
}


class RegistroTests(TestCase):
    def enviar(self, **cambios):
        return self.client.post(reverse('registro'), {**FORMULARIO_REGISTRO, **cambios})

    def test_registro_valido_crea_usuario_perfil_rol_y_sesion(self):
        respuesta = self.enviar()

        self.assertRedirects(respuesta, reverse('inicio'))
        usuario = User.objects.get(username='camila')
        self.assertEqual(usuario.perfil.barrio, 'Granada')
        self.assertEqual(usuario.perfil.telefono, '3109876543')
        self.assertTrue(usuario.groups.filter(name=ROL_CLIENTE).exists())
        self.assertEqual(self.client.get(reverse('perfil')).status_code, 200)

    def test_la_clave_se_guarda_cifrada(self):
        self.enviar()
        usuario = User.objects.get(username='camila')
        self.assertNotEqual(usuario.password, CLAVE)
        self.assertTrue(usuario.check_password(CLAVE))

    def test_mensaje_de_bienvenida_tras_registrarse(self):
        respuesta = self.enviar()
        mensajes = [str(m) for m in respuesta.wsgi_request._messages]
        self.assertTrue(any('Bienvenido(a), Camila' in m for m in mensajes))

    def test_claves_distintas_no_crean_usuario(self):
        respuesta = self.enviar(password2='otra-clave-distinta')
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Las contraseñas no coinciden.')
        self.assertFalse(User.objects.filter(username='camila').exists())

    def test_usuario_repetido_sin_distinguir_mayusculas(self):
        User.objects.create_user('Camila', 'otro@correo.example', CLAVE)
        respuesta = self.enviar()
        self.assertContains(respuesta, 'Ese nombre de usuario ya está en uso.')
        self.assertEqual(User.objects.count(), 1)

    def test_correo_repetido_es_rechazado(self):
        User.objects.create_user('otra', 'camila@correo.example', CLAVE)
        respuesta = self.enviar()
        self.assertContains(respuesta, 'Ya existe una cuenta con ese correo electrónico.')

    def test_correo_sin_arroba_es_rechazado(self):
        respuesta = self.enviar(email='sin-arroba')
        self.assertContains(respuesta, 'El correo electrónico no es válido.')

    def test_correo_sin_punto_en_el_dominio_es_rechazado(self):
        respuesta = self.enviar(email='camila@correo')
        self.assertContains(respuesta, 'El correo electrónico no es válido.')

    def test_clave_comun_es_rechazada(self):
        respuesta = self.enviar(password='12345678', password2='12345678')
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(User.objects.filter(username='camila').exists())

    def test_nombre_obligatorio(self):
        respuesta = self.enviar(first_name='')
        self.assertContains(respuesta, 'El nombre es obligatorio.')

    def test_usuario_obligatorio(self):
        respuesta = self.enviar(username='')
        self.assertContains(respuesta, 'El nombre de usuario es obligatorio.')

    def test_telefono_solo_numeros(self):
        respuesta = self.enviar(telefono='310-abc')
        self.assertContains(respuesta, 'El teléfono debe contener solo números.')

    def test_telefono_vacio_es_rechazado(self):
        respuesta = self.enviar(telefono='')
        self.assertContains(respuesta, 'El teléfono es obligatorio.')
        self.assertFalse(User.objects.filter(username='camila').exists())

    def test_varios_errores_se_muestran_juntos(self):
        respuesta = self.enviar(first_name='', email='x', password2='distinta')
        self.assertContains(respuesta, 'El nombre es obligatorio.')
        self.assertContains(respuesta, 'El correo electrónico no es válido.')
        self.assertContains(respuesta, 'Las contraseñas no coinciden.')

    def test_el_formulario_conserva_lo_escrito(self):
        respuesta = self.enviar(email='mal', barrio='Ciudad Jardín')
        self.assertContains(respuesta, 'value="Ciudad Jardín"')
        self.assertContains(respuesta, 'value="camila"')

    def test_quien_ya_tiene_sesion_es_enviado_al_inicio(self):
        usuario = User.objects.create_user('dentro', 'dentro@correo.example', CLAVE)
        self.client.force_login(usuario)
        self.assertRedirects(self.client.get(reverse('registro')), reverse('inicio'))


class SesionTests(TestCase):
    def setUp(self):
        self.usuario = User.objects.create_user('andres', 'andres@correo.example', CLAVE, first_name='Andrés')

    def ingresar(self, **extra):
        return self.client.post(reverse('login'), {'username': 'andres', 'password': CLAVE, **extra})

    def test_ingreso_correcto(self):
        self.assertRedirects(self.ingresar(), reverse('inicio'))

    def test_ingreso_con_clave_incorrecta(self):
        respuesta = self.ingresar(password='incorrecta')
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Usuario o contraseña incorrectos.')

    def test_ingreso_con_usuario_inexistente_da_el_mismo_mensaje(self):
        respuesta = self.ingresar(username='fantasma')
        self.assertContains(respuesta, 'Usuario o contraseña incorrectos.')

    def test_pagina_protegida_envia_al_login_con_next(self):
        respuesta = self.client.get(reverse('perfil'))
        self.assertRedirects(respuesta, f"{reverse('login')}?next={reverse('perfil')}")

    def test_ingreso_regresa_a_la_pagina_pedida(self):
        respuesta = self.ingresar(next=reverse('perfil'))
        self.assertRedirects(respuesta, reverse('perfil'))

    def test_ingreso_ignora_destinos_externos(self):
        respuesta = self.ingresar(next='https://sitio-externo.example/')
        self.assertRedirects(respuesta, reverse('inicio'), fetch_redirect_response=False)

    def test_login_muestra_el_next_recibido_por_get(self):
        respuesta = self.client.get(reverse('login'), {'next': '/catalogo/'})
        self.assertContains(respuesta, 'value="/catalogo/"')

    def test_quien_ya_ingreso_no_ve_el_login(self):
        self.client.force_login(self.usuario)
        self.assertRedirects(self.client.get(reverse('login')), reverse('inicio'))

    def test_salir_solo_acepta_post(self):
        self.client.force_login(self.usuario)
        self.assertEqual(self.client.get(reverse('logout')).status_code, 405)
        self.assertRedirects(self.client.post(reverse('logout')), reverse('inicio'))
        self.assertEqual(self.client.get(reverse('perfil')).status_code, 302)

    def test_menu_cambia_segun_la_sesion(self):
        self.assertContains(self.client.get(reverse('inicio')), 'Crear cuenta')
        self.client.force_login(self.usuario)
        respuesta = self.client.get(reverse('inicio'))
        self.assertContains(respuesta, 'Cerrar sesión')
        self.assertNotContains(respuesta, 'Crear cuenta')

    def test_la_sesion_dura_siete_dias(self):
        from django.conf import settings

        self.assertEqual(settings.SESSION_COOKIE_AGE, 604800)


class RolesTests(TestCase):
    def setUp(self):
        self.rol_cliente, self.rol_admin = crear_roles()
        self.cliente = User.objects.create_user('cliente', 'c@correo.example', CLAVE)
        self.cliente.groups.add(self.rol_cliente)
        self.admin = User.objects.create_user('gestor', 'g@correo.example', CLAVE, is_staff=True)
        self.admin.groups.add(self.rol_admin)

    def test_crear_roles_no_duplica(self):
        crear_roles()
        crear_roles()
        self.assertEqual(Group.objects.filter(name__in=[ROL_CLIENTE, ROL_ADMINISTRADOR]).count(), 2)

    def test_administrador_recibe_los_permisos_del_negocio(self):
        esperados = Permission.objects.filter(
            content_type__app_label__in=['app_usuarios', 'app_catalogo', 'app_pedidos', 'app_agenda']
        ).count()
        self.assertGreater(esperados, 0)
        self.assertEqual(self.rol_admin.permissions.count(), esperados)

    def test_cliente_no_recibe_permisos(self):
        self.assertEqual(self.rol_cliente.permissions.count(), 0)

    def test_es_administrador(self):
        superusuario = User.objects.create_superuser('root', 'root@correo.example', CLAVE)
        self.assertTrue(es_administrador(self.admin))
        self.assertTrue(es_administrador(superusuario))
        self.assertFalse(es_administrador(self.cliente))

    def test_un_anonimo_no_es_administrador(self):
        from django.contrib.auth.models import AnonymousUser

        self.assertFalse(es_administrador(AnonymousUser()))

    def test_el_decorador_conserva_el_nombre_de_la_vista(self):
        def vista_de_ejemplo(request):
            return None

        self.assertEqual(solo_administradores(vista_de_ejemplo).__name__, 'vista_de_ejemplo')

    def test_cliente_no_puede_cargar_datos_de_ejemplo(self):
        self.client.force_login(self.cliente)
        respuesta = self.client.get(reverse('inicializar'))
        self.assertRedirects(respuesta, reverse('inicio'))

    def test_aviso_de_solo_administradores(self):
        self.client.force_login(self.cliente)
        respuesta = self.client.get(reverse('inicializar'), follow=True)
        self.assertContains(respuesta, 'Esta sección es solo para administradores.')

    def test_administrador_si_puede_cargar_datos_de_ejemplo(self):
        self.client.force_login(self.admin)
        self.assertRedirects(self.client.get(reverse('inicializar')), reverse('lista_productos'))

    def test_cliente_no_entra_al_panel(self):
        self.client.force_login(self.cliente)
        self.assertEqual(self.client.get('/admin/app_catalogo/producto/').status_code, 302)

    def test_administrador_entra_al_panel_del_inventario(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get('/admin/app_catalogo/producto/').status_code, 200)

    def test_administrador_sin_is_staff_no_entra_al_panel(self):
        sin_staff = User.objects.create_user('sinstaff', 's@correo.example', CLAVE)
        sin_staff.groups.add(self.rol_admin)
        self.client.force_login(sin_staff)
        self.assertEqual(self.client.get('/admin/app_catalogo/producto/').status_code, 302)


class PerfilYMascotasTests(TestCase):
    def setUp(self):
        self.usuario = User.objects.create_user('sofia', 'sofia@correo.example', CLAVE)
        self.vecino = User.objects.create_user('vecino', 'vecino@correo.example', CLAVE)
        self.client.force_login(self.usuario)

    def registrar(self, **cambios):
        datos = {'nombre': 'Toby', 'especie': 'PERRO', 'raza': 'Criollo', 'edad_anios': '3'}
        return self.client.post(reverse('nueva_mascota'), {**datos, **cambios})

    def test_perfil_se_crea_si_el_usuario_no_lo_tenia(self):
        self.assertFalse(Perfil.objects.filter(usuario=self.usuario).exists())
        self.assertEqual(self.client.get(reverse('perfil')).status_code, 200)
        self.assertTrue(Perfil.objects.filter(usuario=self.usuario).exists())

    def test_perfil_muestra_solo_mascotas_propias(self):
        Mascota.objects.create(propietario=self.usuario, nombre='Toby')
        Mascota.objects.create(propietario=self.vecino, nombre='Fantasmita')
        respuesta = self.client.get(reverse('perfil'))
        self.assertContains(respuesta, 'Toby')
        self.assertNotContains(respuesta, 'Fantasmita')

    def test_perfil_sin_mascotas_muestra_aviso(self):
        self.assertContains(self.client.get(reverse('perfil')), 'Aún no ha registrado mascotas.')

    def test_perfil_exige_sesion(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse('perfil')).status_code, 302)

    def test_nueva_mascota_exige_sesion(self):
        self.client.logout()
        respuesta = self.client.get(reverse('nueva_mascota'))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse('login'), respuesta.url)

    def test_mascota_valida_queda_a_nombre_del_usuario(self):
        respuesta = self.registrar()
        self.assertRedirects(respuesta, reverse('perfil'))
        mascota = Mascota.objects.get()
        self.assertEqual(mascota.propietario, self.usuario)
        self.assertEqual(mascota.edad_anios, 3)

    def test_nombre_de_mascota_obligatorio(self):
        respuesta = self.registrar(nombre='')
        self.assertContains(respuesta, 'El nombre de la mascota es obligatorio.')
        self.assertEqual(Mascota.objects.count(), 0)

    def test_especie_invalida(self):
        respuesta = self.registrar(especie='DRAGON')
        self.assertContains(respuesta, 'Seleccione una especie válida.')

    def test_edad_que_no_es_numero(self):
        respuesta = self.registrar(edad_anios='abc')
        self.assertContains(respuesta, 'La edad debe ser un número entero entre 0 y 40.')
        self.assertContains(respuesta, 'value="Toby"')

    def test_edad_negativa_o_excesiva(self):
        self.assertContains(self.registrar(edad_anios='-2'), 'entre 0 y 40')
        self.assertContains(self.registrar(edad_anios='41'), 'entre 0 y 40')
        self.assertEqual(Mascota.objects.count(), 0)

    def test_representacion_en_texto(self):
        mascota = Mascota.objects.create(propietario=self.usuario, nombre='Mia', especie='GATO')
        self.assertEqual(str(mascota), 'Mia (Gato)')
        self.assertEqual(str(Perfil.objects.create(usuario=self.usuario)), 'Perfil de sofia')

    def test_relacion_inversa_de_mascotas(self):
        Mascota.objects.create(propietario=self.usuario, nombre='Uno')
        Mascota.objects.create(propietario=self.usuario, nombre='Dos')
        self.assertEqual(self.usuario.mascotas.count(), 2)
