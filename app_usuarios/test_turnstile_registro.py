import json
from unittest.mock import patch

from django.test import RequestFactory, SimpleTestCase, override_settings

from .antibot import validar_desafio


@override_settings(IS_RENDER=True, DEBUG=False, TURNSTILE_SITE_KEY="publica",
                   TURNSTILE_SECRET_KEY="privada-ficticia")
@patch("app_usuarios.antibot.urlopen")
class TurnstileRegistroTests(SimpleTestCase):
    def solicitud(self, token="ejemplo-privado"):
        return RequestFactory().post("/", {"cf-turnstile-response": token})

    def test_acepta_registro_verificado(self, abrir):
        abrir.return_value.__enter__.return_value.read.return_value = json.dumps(
            {"success": True, "hostname": "testserver", "action": "registro"})
        self.assertTrue(validar_desafio(self.solicitud(), "registro"))

    def test_rechazo_sin_filtrar_datos(self, abrir):
        for motivo in ("invalid-input-secret", "timeout-or-duplicate", "invalid-input-response"):
            abrir.return_value.__enter__.return_value.read.return_value = json.dumps(
                {"success": False, "error-codes": [motivo, "ejemplo-privado"]})
            with self.assertLogs("app_usuarios.antibot", level="WARNING") as registro:
                self.assertFalse(validar_desafio(self.solicitud(), "registro"))
            self.assertIn(motivo, registro.output[0])
            self.assertNotIn("ejemplo-privado", registro.output[0])
            self.assertNotIn("privada-ficticia", registro.output[0])

    def test_exige_dominio_y_accion(self, abrir):
        for host, accion in (("otro.example", "registro"), ("testserver", "login")):
            abrir.return_value.__enter__.return_value.read.return_value = json.dumps(
                {"success": True, "hostname": host, "action": accion})
            with self.assertLogs("app_usuarios.antibot", level="WARNING"):
                self.assertFalse(validar_desafio(self.solicitud(), "registro"))

    def test_sin_token_no_consulta_cloudflare(self, abrir):
        with self.assertLogs("app_usuarios.antibot", level="WARNING") as registro:
            self.assertFalse(validar_desafio(self.solicitud(""), "registro"))
        self.assertIn("falta_token", registro.output[0])
        abrir.assert_not_called()

    def test_campo_oculto_no_bloquea_si_turnstile_aprueba(self, abrir):
        abrir.return_value.__enter__.return_value.read.return_value = json.dumps(
            {"success": True, "hostname": "testserver", "action": "registro"})
        solicitud = RequestFactory().post(
            "/", {"cf-turnstile-response": "ejemplo", "sitio_contacto": "3001234567"})
        with self.assertLogs("app_usuarios.antibot", level="WARNING"):
            self.assertTrue(validar_desafio(solicitud, "registro"))

    def test_mensaje_segun_motivo(self, abrir):
        from .antibot import mensaje_para
        solicitud = self.solicitud("")
        with self.assertLogs("app_usuarios.antibot", level="WARNING"):
            validar_desafio(solicitud, "registro")
        self.assertIn("visto bueno de Cloudflare", mensaje_para(solicitud))
