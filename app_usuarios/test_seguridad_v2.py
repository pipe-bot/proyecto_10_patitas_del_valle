import re
from unittest.mock import patch
from django.contrib.auth.models import User
from django.core import mail
from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from app_usuarios.models import Perfil, VerificacionCorreo
from app_usuarios.test_helpers import sesion_verificada
from app_usuarios.tests import DATOS_VALIDOS
from app_catalogo.models import Categoria, Producto, Servicio


@override_settings(VERIFICAR_CORREO=True)
class SeguridadV2Tests(TestCase):
    def test_registro_rechaza_vacios_y_correo_distinto(self):
        for cambios in ({'telefono': ''}, {'telefono': '-123456789'}, {'username': '   '},
                        {'email2': 'otro@example.com'}, {'last_name': ''}):
            with self.subTest(cambios=cambios):
                self.client.post(reverse('registro'), {**DATOS_VALIDOS, **cambios})
                self.assertFalse(User.objects.exists())

    def test_admin_nuevo_ingresa_sin_depender_del_correo(self):
        usuario = User.objects.create_superuser('root', 'root@example.com', 'ClaveSegura#2026')
        datos = {'username': usuario.username, 'password': 'ClaveSegura#2026', 'next': '/admin/'}
        self.assertRedirects(self.client.post(reverse('admin:login'), datos), reverse('admin:index'))
        self.assertEqual(self.client.get('/admin/').status_code, 200)
        self.assertFalse(VerificacionCorreo.objects.exists())
        self.assertFalse(mail.outbox)

    def test_fallo_de_correo_no_bloquea_ingreso(self):
        usuario = User.objects.create_user('ana', 'ana@example.com', 'ClaveSegura#2026')
        Perfil.objects.create(usuario=usuario, correo_confirmado=usuario.email)
        with patch('app_usuarios.seguridad.send_mail', side_effect=RuntimeError('simulado')):
            respuesta = self.client.post(reverse('login'), {'email': usuario.email, 'password': 'ClaveSegura#2026'})
        self.assertRedirects(respuesta, reverse("inicio"))
        self.assertEqual(self.client.session['_auth_user_id'], str(usuario.pk))
        self.assertFalse(VerificacionCorreo.objects.exists())

    def test_limite_de_intentos_de_clave(self):
        usuario = User.objects.create_user('ana', 'ana@example.com', 'ClaveSegura#2026')
        for _ in range(10):
            self.client.post(reverse('login'), {'email': usuario.email, 'password': 'incorrecta'})
        respuesta = self.client.post(reverse('login'), {'email': usuario.email, 'password': 'ClaveSegura#2026'})
        self.assertContains(respuesta, 'Demasiados intentos')
        self.assertFalse(mail.outbox)

    def test_correo_unico_en_base_de_datos(self):
        User.objects.create_user('ana', 'ana@example.com')
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user('otra', 'ANA@example.com')

    def test_precio_negativo_admin_y_base(self):
        admin = User.objects.create_superuser('root', 'root@example.com')
        sesion_verificada(self.client, admin)
        cat = Categoria.objects.create(nombre='Alimento')
        url = reverse('admin:app_catalogo_producto_add')
        datos = {'nombre': 'Prueba', 'precio': '-10', 'stock': '5', 'categoria': cat.pk, 'disponible': 'on', '_save': 'Guardar'}
        respuesta = self.client.post(url, datos)
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('precio', respuesta.context['adminform'].form.errors)
        self.assertFalse(Producto.objects.exists())
        with self.assertRaises(IntegrityError), transaction.atomic():
            Producto.objects.create(nombre='Negativo', categoria=cat, precio=-1, stock=5)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Servicio.objects.create(nombre='Inválido', tipo='PASEO', precio=1000, duracion_minutos=0)

    def test_csrf_requerido_en_login_y_carrito(self):
        cliente = Client(enforce_csrf_checks=True)
        self.assertEqual(cliente.post(reverse('login'), {}).status_code, 403)
        self.assertEqual(cliente.post(reverse('agregar_al_carrito', args=[1]), {'cantidad': 1}).status_code, 403)

    def test_recuperacion_envia_enlace_sin_autenticar(self):
        User.objects.create_user('ana', 'ana@example.com', 'ClaveSegura#2026')
        self.assertRedirects(self.client.post(reverse('password_reset'), {'email':'ana@example.com'}), reverse('password_reset_done'))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('/usuarios/recuperar/', mail.outbox[0].body)
        self.assertNotIn('_auth_user_id', self.client.session)
