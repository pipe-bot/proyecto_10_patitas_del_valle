"""Envío por HTTPS (compatible con servicios gratuitos de Render)."""
import json
from urllib.request import Request, urlopen
from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend


class ResendBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        enviados = 0
        for mensaje in email_messages:
            try:
                if not settings.RESEND_API_KEY or not settings.DEFAULT_FROM_EMAIL:
                    raise RuntimeError('Configure el proveedor de correo')
                datos = {'from': mensaje.from_email, 'to': mensaje.to,
                         'subject': mensaje.subject, 'text': mensaje.body}
                for contenido, tipo in getattr(mensaje, "alternatives", ()):
                    if tipo == "text/html":
                        datos["html"] = contenido
                peticion = Request('https://api.resend.com/emails',
                    data=json.dumps(datos).encode(), method='POST', headers={
                        'Authorization': 'Bearer ' + settings.RESEND_API_KEY,
                        'Content-Type': 'application/json', 'User-Agent': 'PatitasDelValle/2.0'})
                with urlopen(peticion, timeout=10) as respuesta:
                    if not 200 <= respuesta.status < 300:
                        raise RuntimeError('El proveedor rechazó el correo')
                enviados += 1
            except Exception:
                if not self.fail_silently:
                    # Evita que detalles de la API o credenciales aparezcan en logs.
                    raise RuntimeError('No se pudo enviar el correo') from None
        return enviados
