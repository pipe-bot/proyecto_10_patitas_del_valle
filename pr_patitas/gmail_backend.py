# para enviar los correos no necesitamos leer la bandeja de entrada
import base64
import json
import socket
import ssl
import time
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend
from django.views.decorators.debug import sensitive_variables


class SinRedireccion(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


@sensitive_variables()
def _abrir(solicitud):
    cliente = build_opener(SinRedireccion())
    try:
        return cliente.open(solicitud, timeout=30)
    except OSError as error:
        causa = error.reason if isinstance(error, URLError) else error
        # Solo se repite si no se pudo resolver el nombre antes de conectar.
        # Tras un timeout o un corte Gmail podría haber recibido el mensaje.
        if not isinstance(causa, socket.gaierror):
            raise
    time.sleep(1)
    return cliente.open(solicitud, timeout=30)


@sensitive_variables()
def _post(url, datos, headers, etapa):
    solicitud = Request(url, data=datos, headers=headers, method="POST")
    try:
        with _abrir(solicitud) as respuesta:
            resultado = json.load(respuesta)
        if isinstance(resultado, dict):
            return resultado
    except HTTPError as error:
        error.close()
        raise OSError(f"Gmail rechazó {etapa} (HTTP {error.code}).") from None
    except ValueError:
        raise OSError(f"Google devolvió una respuesta ilegible durante {etapa}.") from None
    except (OSError, HTTPException) as error:
        causa = error.reason if isinstance(error, URLError) else error
        if isinstance(causa, TimeoutError):
            detalle = "Se agotó el tiempo de espera."
        elif isinstance(causa, socket.gaierror):
            detalle = f"No se pudo resolver {solicitud.host} en dos intentos (DNS {causa.errno})."
        elif isinstance(causa, ssl.SSLCertVerificationError):
            detalle = "No se pudo verificar el certificado de Google."
        elif isinstance(causa, ssl.SSLError):
            detalle = "Falló la conexión segura con Google (TLS)."
        elif isinstance(causa, (ConnectionError, HTTPException)):
            detalle = "La conexión con Google se interrumpió."
        else:
            detalle = f"Error de conexión ({type(causa).__name__}, código {getattr(causa, 'errno', None)})."
        # Nunca incluir la petición, el token o el cuerpo del correo en el error.
        raise OSError(f"Gmail no confirmó {etapa}. {detalle}") from None
    raise OSError("Respuesta inesperada de Gmail.")


@sensitive_variables()
def _token():
    if not all((settings.GMAIL_CLIENT_ID, settings.GMAIL_CLIENT_SECRET, settings.GMAIL_REFRESH_TOKEN)):
        raise OSError("Configuración de Gmail incompleta.")
    datos = urlencode({
        "client_id": settings.GMAIL_CLIENT_ID,
        "client_secret": settings.GMAIL_CLIENT_SECRET,
        "refresh_token": settings.GMAIL_REFRESH_TOKEN,
        "grant_type": "refresh_token",
    }).encode("ascii")
    respuesta = _post("https://oauth2.googleapis.com/token", datos,
                      {"Content-Type": "application/x-www-form-urlencoded"}, "la autorización")
    if not respuesta.get("access_token"):
        raise OSError("Google no concedió acceso al correo.")
    return respuesta["access_token"]


class GmailBackend(BaseEmailBackend):
    @sensitive_variables()
    def send_messages(self, email_messages):
        enviados = 0
        token = None
        for correo in email_messages or ():
            if not correo.recipients():
                continue
            try:
                if correo.bcc:
                    raise ValueError("Este servicio de notificaciones no admite copia oculta.")
                mensaje = correo.message()
                mensaje.replace_header("From", settings.DEFAULT_FROM_EMAIL)
                raw = base64.urlsafe_b64encode(mensaje.as_bytes(linesep="\r\n")).decode("ascii")
                # si ya tenemos el permiso de gmail lo usamos para los demas correos del envio
                token = token or _token()
                resultado = _post(
                    "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                    json.dumps({"raw": raw}).encode("ascii"),
                    {"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                    "el envío",
                )
                # solo contamos el envio si gmail devuelve el id del mensaje
                if not resultado.get("id"):
                    raise OSError("Gmail no confirmó el envío.")
                enviados += 1
            except (OSError, ValueError):
                if not self.fail_silently:
                    raise
        return enviados
