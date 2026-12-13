from django.test import override_settings
from app_usuarios.test_helpers import sesion_verificada
from django.contrib.auth.models import Group, User
from django.core import mail
from django.utils import timezone
from datetime import timedelta
import re
from .models import VerificacionCorreo
from django.test import TestCase
from django.urls import reverse

from .models import Perfil
from .permisos import ROL_ADMINISTRADOR, ROL_CLIENTE, crear_roles, es_administrador

DATOS_VALIDOS = {
    "first_name": "Laura",
    "last_name": "Gómez",
    "username": "laura",
    "email": "laura@correo.example",
    "email2": "laura@correo.example",
    "telefono": "3001234567",
    "barrio": "San Fernando",
    "direccion": "Calle 5 # 38-20",
    "password": "ClaveSegura#2026",
    "password2": "ClaveSegura#2026",
}


@override_settings(VERIFICAR_CORREO=True)
class RegistroTests(TestCase):
    def test_registro_valido_crea_usuario_perfil_rol_y_verificacion(self):
        respuesta = self.client.post(reverse("registro"), DATOS_VALIDOS)

        self.assertRedirects(respuesta, reverse("verificar_correo"))
        self.assertFalse(User.objects.filter(username="laura").exists())
        # Solo se confirma el registro. El ingreso posterior no envía otro código.
        self.assertNotIn('_auth_user_id', self.client.session)
        codigo = re.search(r'\b[0-9]{6}\b', mail.outbox[-1].body).group()
        self.assertRedirects(self.client.post(reverse('verificar_correo'), {'codigo': codigo}), reverse('login'))
        self.assertNotIn('_auth_user_id', self.client.session)
        usuario = User.objects.get(username="laura")
        self.assertTrue(Perfil.objects.filter(usuario=usuario, barrio="San Fernando").exists())
        self.assertTrue(usuario.groups.filter(name=ROL_CLIENTE).exists())
        self.assertTrue(usuario.check_password(DATOS_VALIDOS["password"]))
        self.assertEqual(usuario.perfil.correo_confirmado, usuario.email)
        self.assertRedirects(self.client.post(reverse("login"), {
            "email": usuario.email, "password": DATOS_VALIDOS["password"]
        }), reverse("inicio"))
        self.assertEqual(len(mail.outbox), 1)

    def test_contrasenas_distintas_no_crean_usuario(self):
        datos = {**DATOS_VALIDOS, "password2": "otra-clave"}
        respuesta = self.client.post(reverse("registro"), datos)

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Las contraseñas no coinciden.")
        self.assertFalse(User.objects.filter(username="laura").exists())

    def test_usuario_duplicado_es_rechazado(self):
        User.objects.create_user("laura", "otro@correo.example", "ClaveSegura#2026")
        respuesta = self.client.post(reverse("registro"), DATOS_VALIDOS)

        self.assertContains(respuesta, "Ese nombre de usuario ya está en uso.")
        self.assertEqual(User.objects.filter(username="laura").count(), 1)

    def test_correo_invalido_es_rechazado(self):
        respuesta = self.client.post(reverse("registro"), {**DATOS_VALIDOS, "email": "sin-arroba"})
        self.assertContains(respuesta, "El correo electrónico no es válido.")

    def test_contrasena_muy_comun_es_rechazada(self):
        datos = {**DATOS_VALIDOS, "password": "12345678", "password2": "12345678"}
        respuesta = self.client.post(reverse("registro"), datos)
        self.assertFalse(User.objects.filter(username="laura").exists())
        self.assertEqual(respuesta.status_code, 200)


@override_settings(VERIFICAR_CORREO=True)
class SesionTests(TestCase):
    def setUp(self):
        self.usuario = User.objects.create_user("carlos", "carlos@correo.example", "ClaveSegura#2026")
        Perfil.objects.create(usuario=self.usuario, correo_confirmado=self.usuario.email)

    def solicitar_codigo_registro(self):
        respuesta = self.client.post(reverse('registro'), DATOS_VALIDOS)
        self.assertRedirects(respuesta, reverse('verificar_correo'))
        self.assertNotIn('_auth_user_id', self.client.session)
        return re.search(r'\b[0-9]{6}\b', mail.outbox[-1].body).group()

    def test_login_correcto(self):
        respuesta = self.client.post(reverse('login'), {'email': self.usuario.email, 'password': 'ClaveSegura#2026'})
        self.assertFalse(mail.outbox)
        self.assertRedirects(respuesta, reverse('inicio'))
        self.assertEqual(self.client.get(reverse('perfil')).status_code, 200)
        self.assertFalse(VerificacionCorreo.objects.exists())

    def test_codigo_vencido(self):
        codigo = self.solicitar_codigo_registro()
        VerificacionCorreo.objects.update(expira=timezone.now()-timedelta(seconds=1))
        self.client.post(reverse('verificar_correo'), {'codigo': codigo})
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_intentos_de_codigo_agotados(self):
        codigo = self.solicitar_codigo_registro()
        incorrecto = '000000' if codigo != '000000' else '111111'
        for _ in range(5):
            self.client.post(reverse('verificar_correo'), {'codigo': incorrecto})
        self.client.post(reverse('verificar_correo'), {'codigo': codigo})
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_otra_sesion_no_puede_usar_codigo(self):
        from django.test import Client
        codigo = self.solicitar_codigo_registro()
        otro = Client()
        otro.post(reverse('verificar_correo'), {'codigo': codigo})
        self.assertNotIn('_auth_user_id', otro.session)

    def test_admin_login_nativo_sin_codigo(self):
        entrada = self.client.get(reverse('admin:index'), follow=True)
        self.assertTemplateUsed(entrada, 'admin/login.html')
        self.assertContains(entrada, 'name="username"')
        destino = reverse('admin:index')
        self.assertContains(entrada, f'<input type="hidden" name="next" value="{destino}">', html=True)
        admin = User.objects.create_superuser('root', 'root@correo.example', 'ClaveSegura#2026')
        respuesta = self.client.post(reverse('admin:login'), {
            'username': admin.username,
            'password': 'ClaveSegura#2026',
            'next': destino,
        })
        self.assertRedirects(respuesta, reverse('admin:index'))
        self.assertFalse(mail.outbox)
        self.assertEqual(self.client.session['_auth_user_id'], str(admin.pk))

    def test_sesion_cliente_no_autoriza_panel(self):
        self.client.force_login(self.usuario)
        self.assertEqual(self.client.get(reverse('perfil')).status_code, 200)
        self.assertEqual(self.client.get(reverse('admin:index')).status_code, 302)


    def test_login_incorrecto_muestra_error(self):
        respuesta = self.client.post(reverse("login"), {"email": "carlos@correo.example", "password": "mala"})
        self.assertContains(respuesta, "Correo o contraseña incorrectos.")

    def test_pagina_protegida_redirige_al_login_con_next(self):
        respuesta = self.client.get(reverse("perfil"))
        self.assertRedirects(respuesta, f"{reverse('login')}?next={reverse('perfil')}")

    def test_login_vuelve_a_la_pagina_solicitada(self):
        destino = reverse('perfil')
        respuesta = self.client.post(reverse('login'), {
            'email': self.usuario.email, 'password': 'ClaveSegura#2026', 'next': destino})
        self.assertRedirects(respuesta, destino)

    def test_login_no_redirige_a_sitios_externos(self):
        respuesta = self.client.post(reverse('login'), {
            'email': self.usuario.email, 'password': 'ClaveSegura#2026', 'next': 'https://sitio-malicioso.example/'})
        self.assertRedirects(respuesta, reverse('inicio'))

    def test_logout_solo_acepta_post(self):
        sesion_verificada(self.client, self.usuario)
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        respuesta = self.client.post(reverse("logout"))
        self.assertRedirects(respuesta, reverse("inicio"))
        self.assertEqual(self.client.get(reverse("perfil")).status_code, 302)
