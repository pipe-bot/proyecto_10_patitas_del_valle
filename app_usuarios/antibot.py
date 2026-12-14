"""Validación del desafío en el servidor. La clave privada nunca se envía al navegador."""
import json
import logging
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from django.conf import settings
from http.client import HTTPException

logger = logging.getLogger(__name__)
CODIGOS = {
    "missing-input-secret", "invalid-input-secret", "missing-input-response",
    "invalid-input-response", "bad-request", "timeout-or-duplicate", "internal-error",
}


def _rechazar(motivo):
    # Solo motivos internos o códigos conocidos, nunca el POST ni la respuesta completa.
    logger.warning("Turnstile rechazado: %s", motivo)
    return False


def contexto(request):
    return {"turnstile_publica": (settings.TURNSTILE_SITE_KEY or "").strip()}


def validar_desafio(request, accion):
    if request.POST.get("sitio_contacto"):
        return _rechazar("campo_oculto_relleno")
    publica = (settings.TURNSTILE_SITE_KEY or "").strip()
    privada = (settings.TURNSTILE_SECRET_KEY or "").strip()
    if not (publica or privada) and (settings.DEBUG or not settings.IS_RENDER):
        return True
    if not publica or not privada:
        return _rechazar("configuracion_incompleta")
    token = request.POST.get("cf-turnstile-response", "")
    if not token.strip():
        return _rechazar("falta_token")
    if len(token) > 2048:
        return _rechazar("token_demasiado_largo")
    cuerpo = urlencode({"secret": privada, "response": token}).encode()
    peticion = Request("https://challenges.cloudflare.com/turnstile/v0/siteverify", data=cuerpo)
    try:
        with urlopen(peticion, timeout=5) as respuesta:
            datos = json.loads(respuesta.read(16384))
    except HTTPError as error:
        error.close()
        return _rechazar(f"HTTP_{error.code}")
    except (OSError, HTTPException):
        return _rechazar("fallo_conexion")
    except ValueError:
        return _rechazar("respuesta_ilegible")
    if not isinstance(datos, dict):
        return _rechazar("respuesta_ilegible")
    if datos.get("success") is not True:
        codigos = datos.get("error-codes")
        if isinstance(codigos, list):
            seguros = sorted({c for c in codigos if isinstance(c, str) and c in CODIGOS})
            if seguros:
                return _rechazar(",".join(seguros))
        return _rechazar("rechazo_sin_codigo_conocido")
    host = urlsplit("//" + request.get_host()).hostname
    if datos.get("hostname") != host:
        return _rechazar("dominio_distinto")
    if datos.get("action") != accion:
        return _rechazar("accion_distinta")
    return True
