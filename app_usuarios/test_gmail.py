import base64
import json
import socket
import ssl
from urllib.error import URLError
from email import message_from_bytes
from unittest.mock import patch

from django.core.mail import EmailMultiAlternatives
from django.test import SimpleTestCase, override_settings

from pr_patitas.gmail_backend import GmailBackend, _post


class ConexionGmailTests(SimpleTestCase):
    @patch("pr_patitas.gmail_backend.time.sleep")
    @patch("pr_patitas.gmail_backend.build_opener")
    def test_dns_temporal_se_recupera(self, abrir, pausa):
        from io import BytesIO
        conexion = abrir.return_value.open
        conexion.side_effect = [URLError(socket.gaierror(-3, "DNS")), BytesIO(b'{"id": "ok"}')]
        respuesta = _post("https://example.com/", b"prueba", {}, "el envío")
        self.assertEqual(respuesta["id"], "ok")
        self.assertEqual(conexion.call_count, 2)
        pausa.assert_called_once_with(1)

    @patch("pr_patitas.gmail_backend.time.sleep")
    @patch("pr_patitas.gmail_backend.build_opener")
    def test_dns_persistente_se_detiene_en_dos_intentos(self, abrir, pausa):
        conexion = abrir.return_value.open
        conexion.side_effect = URLError(socket.gaierror(11001, "privado"))
        with self.assertRaisesRegex(OSError, "DNS 11001") as fallo:
            _post("https://example.com/", b"privado", {}, "el envío")
        self.assertNotIn("privado", str(fallo.exception))
        self.assertEqual(conexion.call_count, 2)
        pausa.assert_called_once_with(1)

    @patch("pr_patitas.gmail_backend.build_opener")
    def test_diagnostico_sin_datos_privados_ni_reenvios(self, abrir):
        for causa, texto in (
            (TimeoutError("privado"), "tiempo de espera"),
            (ssl.SSLCertVerificationError("privado"), "certificado"),
            (ConnectionResetError("privado"), "interrumpió"),
        ):
            with self.subTest(causa=type(causa).__name__):
                conexion = abrir.return_value.open
                conexion.reset_mock()
                conexion.side_effect = URLError(causa)
                with self.assertRaisesRegex(OSError, texto) as fallo:
                    _post("https://example.com/", b"privado", {}, "el envío")
                self.assertNotIn("privado", str(fallo.exception))
                conexion.assert_called_once()


@override_settings(
    GMAIL_CLIENT_ID="cliente-prueba", GMAIL_CLIENT_SECRET="secreto-prueba",
    GMAIL_REFRESH_TOKEN="renovacion-prueba", DEFAULT_FROM_EMAIL="Patitas <info@example.com>",
)
@patch("pr_patitas.gmail_backend._post")
class PruebasGmail(SimpleTestCase):
    def setUp(self):
        self.mensaje = EmailMultiAlternatives("Verificación", "Código de prueba", to=["ana@example.com"])
        self.mensaje.attach_alternative("<p>Código de prueba</p>", "text/html")

    def test_envio_conserva_destino_y_html(self, post):
        post.side_effect = [{"access_token": "temporal"}, {"id": "prueba"}]
        self.assertEqual(GmailBackend().send_messages([self.mensaje]), 1)
        url, datos, headers, _ = post.call_args.args
        self.assertEqual(url, "https://gmail.googleapis.com/gmail/v1/users/me/messages/send")
        self.assertEqual(headers["Authorization"], "Bearer temporal")
        correo = message_from_bytes(base64.urlsafe_b64decode(json.loads(datos)["raw"]))
        self.assertEqual(correo["To"], "ana@example.com")
        self.assertEqual(correo["From"], "Patitas <info@example.com>")
        self.assertEqual(correo.get_payload(1).get_content_type(), "text/html")

    def test_autorizacion_rechazada_no_envia(self, post):
        post.return_value = {"error": "invalid_grant"}
        with self.assertRaises(OSError):
            GmailBackend().send_messages([self.mensaje])
        self.assertEqual(post.call_count, 1)

    def test_sin_confirmacion_no_cuenta_como_enviado(self, post):
        post.side_effect = [{"access_token": "temporal"}, {}]
        self.assertEqual(GmailBackend(fail_silently=True).send_messages([self.mensaje]), 0)

    @override_settings(GMAIL_REFRESH_TOKEN="")
    def test_credenciales_incompletas_no_hacen_solicitudes(self, post):
        with self.assertRaises(OSError):
            GmailBackend().send_messages([self.mensaje])
        post.assert_not_called()
