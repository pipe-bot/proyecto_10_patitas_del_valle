import json
import re
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core import mail
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import VerificacionCorreo
from .tests import DATOS_VALIDOS


@override_settings(VERIFICAR_CORREO=True, TURNSTILE_SITE_KEY="", TURNSTILE_SECRET_KEY="",
                   IS_RENDER=False, ORIGEN_PUBLICO="https://patitas.example")
class AltaSeguraTests(TestCase):
    def solicitar(self):
        respuesta = self.client.post(reverse("registro"), DATOS_VALIDOS)
        self.assertRedirects(respuesta, reverse("verificar_correo"))
        mensaje = mail.outbox[-1]
        self.assertEqual(mensaje.to, [DATOS_VALIDOS["email"]])
        self.assertNotIn(DATOS_VALIDOS["password"], mensaje.body)
        self.assertFalse(User.objects.exists())
        self.assertNotIn("password", VerificacionCorreo.objects.get().alta)
        enlace = re.search(r"https://patitas\.example/usuarios/confirmar-cuenta/#(\S+)", mensaje.body)
        self.assertIn(enlace[0], mensaje.alternatives[0].content)
        return enlace[1]

    def test_campos_obligatorios(self):
        for campo in DATOS_VALIDOS:
            with self.subTest(campo=campo):
                datos = {**DATOS_VALIDOS, campo: ""}
                respuesta = self.client.post(reverse("registro"), datos)
                self.assertTrue(respuesta.context["errores"])
        self.assertFalse(mail.outbox)
        self.assertFalse(User.objects.exists())

    def test_nombre_compuesto_envia_verificacion_sin_crear_cuenta(self):
        datos = {**DATOS_VALIDOS, "first_name": "Ana María", "last_name": "Pérez García"}
        self.client.post(reverse("registro"), datos)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [datos["email"]])
        self.assertFalse(User.objects.exists())

    def test_espacios(self):
        for campo, valor in (("first_name"," Laura"), ("first_name","Ana  María"), ("last_name","Pérez "),
                             ("first_name","Pedro3"), ("username","mi nombre"), ("username","a\u200bb"),
                             ("email"," laura@correo.example"), ("email2","laura@correo.example "),
                             ("telefono","300 1234567"), ("barrio","San  Pedro"), ("direccion"," Calle 5"),
                             ("direccion","Calle\u00a05"), ("password","Clave Segura#2026")):
            with self.subTest(campo=campo):
                datos = {**DATOS_VALIDOS, campo: valor}
                if campo == "password":
                    datos["password2"] = valor
                respuesta = self.client.post(reverse("registro"), datos)
                self.assertTrue(respuesta.context["errores"])
        self.assertFalse(mail.outbox)

    def test_trampa_y_campos_repetidos(self):
        for campo, valor, estado in (("sitio_contacto","web",403), ("email",["a","b"],400)):
            respuesta = self.client.post(reverse("registro"), {**DATOS_VALIDOS, campo:valor})
            self.assertEqual(respuesta.status_code, estado)
        self.assertFalse(VerificacionCorreo.objects.exists())

    def test_enlace_desde_otro_dispositivo_con_csrf_y_sin_reuso(self):
        token = self.solicitar()
        cliente = Client(enforce_csrf_checks=True)
        url = reverse("confirmar_alta")
        self.assertContains(cliente.get(url), "Confirmar mi cuenta")
        self.assertFalse(User.objects.exists())
        self.assertEqual(cliente.post(url, {"token":token}).status_code,403)
        datos = {"csrfmiddlewaretoken":cliente.cookies["csrftoken"].value, "token":token}
        self.assertRedirects(cliente.post(url, datos), reverse("login"))
        self.assertEqual(User.objects.count(), 1)
        self.assertNotIn("_auth_user_id", cliente.session)
        self.assertEqual(cliente.post(url, datos).status_code,400)
        self.assertFalse(VerificacionCorreo.objects.exists())

    def test_alterado_o_vencido(self):
        token = self.solicitar()
        url = reverse("confirmar_alta")
        self.assertEqual(self.client.post(url, {"token":token[:-1]+"!"}).status_code,400)
        VerificacionCorreo.objects.update(expira=timezone.now()-timedelta(minutes=1))
        self.assertEqual(self.client.post(url, {"token":token}).status_code,400)
        self.assertFalse(User.objects.exists())

    def test_codigo_invalida_enlace(self):
        token = self.solicitar()
        codigo = re.search(r"\b[0-9]{6}\b", mail.outbox[0].body)[0]
        self.client.post(reverse("verificar_correo"), {"codigo":codigo})
        self.assertEqual(self.client.post(reverse("confirmar_alta"), {"token":token}).status_code,400)
        self.assertEqual(User.objects.count(), 1)

    @patch("app_usuarios.seguridad.send_mail", side_effect=OSError)
    def test_fallo_no_reserva_usuario(self, enviar):
        self.assertContains(self.client.post(reverse("registro"), DATOS_VALIDOS), "No se pudo enviar")
        self.assertFalse(User.objects.exists())
        self.assertFalse(VerificacionCorreo.objects.exists())

    @override_settings(TURNSTILE_SITE_KEY="publica", TURNSTILE_SECRET_KEY="privada")
    @patch("app_usuarios.antibot.urlopen")
    def test_turnstile(self, abrir):
        url = reverse("registro")
        self.assertNotContains(self.client.get(url), "privada")
        self.assertEqual(self.client.post(url, DATOS_VALIDOS).status_code,403)
        abrir.assert_not_called()
        datos = {**DATOS_VALIDOS, "cf-turnstile-response":"prueba"}
        for host, accion, exito in [("otro.example","registro",True), ("testserver","login",True),
                                    ("testserver","registro",False), ("testserver","registro",True)]:
            resultado = dict(success=exito, hostname=host, action=accion)
            abrir.return_value.__enter__.return_value.read.return_value = json.dumps(resultado).encode()
            esperado = 302 if host=="testserver" and accion=="registro" and exito else 403
            self.assertEqual(self.client.post(url, datos).status_code,esperado)
        self.assertEqual(len(mail.outbox),1)

    @override_settings(TURNSTILE_SITE_KEY="publica", TURNSTILE_SECRET_KEY="privada")
    @patch("app_usuarios.antibot.urlopen",side_effect=TimeoutError)
    def test_fallo_del_desafio(self, abrir):
        for vista in ("registro","login","password_reset"):
            respuesta = self.client.post(reverse(vista), {"cf-turnstile-response":"prueba"})
            self.assertEqual(respuesta.status_code,403)
        self.assertFalse(mail.outbox)

    @override_settings(EMAIL_BACKEND="pr_patitas.email_backend.ResendBackend",
                       DEFAULT_FROM_EMAIL="Patitas <contacto@patitas.example>", RESEND_API_KEY="ficticia")
    @patch("pr_patitas.email_backend.urlopen")
    def test_peticion_resend_simulada(self, abrir):
        abrir.return_value.__enter__.return_value.status = 200
        self.assertRedirects(self.client.post(reverse("registro"), DATOS_VALIDOS), reverse("verificar_correo"))
        contenido = json.loads(abrir.call_args.args[0].data)
        self.assertEqual(contenido["to"], [DATOS_VALIDOS["email"]])
        self.assertIn("Confirmar mi cuenta",contenido["html"])
        self.assertIn("https://patitas.example/usuarios/confirmar-cuenta/#",contenido["text"])
