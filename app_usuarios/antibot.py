# la clave privada se queda en el servidor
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


MENSAJES = {
    "falta_token": "Espere a que aparezca el visto bueno de Cloudflare antes de enviar. "
                   "Si no aparece, abra el enlace directamente en Chrome o Safari.",
    "timeout-or-duplicate": "La verificación venció. Recargue la página y envíe el formulario otra vez.",
    "fallo_conexion": "No pudimos comunicarnos con el servicio de verificación. Intente de nuevo en un momento.",
}
MENSAJE_GENERAL = "No se pudo verificar el formulario. Recargue la página e intente otra vez."


def mensaje_para(request):
    return MENSAJES.get(getattr(request, "motivo_antibot", ""), MENSAJE_GENERAL)


def _rechazar(motivo, request=None):
    # Solo motivos internos o códigos conocidos, nunca el POST ni la respuesta completa.
    logger.warning("Turnstile rechazado: %s", motivo)
    if request is not None:
        request.motivo_antibot = motivo
    return False


def contexto(request):
    return {"turnstile_publica": (settings.TURNSTILE_SITE_KEY or "").strip()}


def validar_desafio(request, accion):
    publica = (settings.TURNSTILE_SITE_KEY or "").strip()
    privada = (settings.TURNSTILE_SECRET_KEY or "").strip()
    # este campo va vacio si lo llenan puede ser un bot
    if request.POST.get("sitio_contacto"):
        # El autocompletar de algunos teléfonos llena este campo oculto.
        # Con Turnstile activo, decide Cloudflare; sin él, el campo trampa es la única barrera.
        if not (publica and privada):
            return _rechazar("campo_oculto_relleno", request)
        logger.warning("Campo oculto relleno; se ignora porque Turnstile está activo.")
    if not (publica or privada) and (settings.DEBUG or not settings.IS_RENDER):
        return True
    if not publica or not privada:
        return _rechazar("configuracion_incompleta", request)
    token = request.POST.get("cf-turnstile-response", "")
    if not token.strip():
        return _rechazar("falta_token", request)
    if len(token) > 2048:
        return _rechazar("token_demasiado_largo", request)
    cuerpo = urlencode({"secret": privada, "response": token}).encode()
    peticion = Request("https://challenges.cloudflare.com/turnstile/v0/siteverify", data=cuerpo)
    try:
        with urlopen(peticion, timeout=5) as respuesta:
            datos = json.loads(respuesta.read(16384))
    except HTTPError as error:
        error.close()
        return _rechazar(f"HTTP_{error.code}", request)
    except (OSError, HTTPException):
        return _rechazar("fallo_conexion", request)
    except ValueError:
        return _rechazar("respuesta_ilegible", request)
    if not isinstance(datos, dict):
        return _rechazar("respuesta_ilegible", request)
    if datos.get("success") is not True:
        codigos = datos.get("error-codes")
        if isinstance(codigos, list):
            seguros = sorted({c for c in codigos if isinstance(c, str) and c in CODIGOS})
            if seguros:
                return _rechazar(",".join(seguros), request)
        return _rechazar("rechazo_sin_codigo_conocido", request)
    # revisamos que la respuesta sea de esta pagina y de este formulario
    host = urlsplit("//" + request.get_host()).hostname
    if datos.get("hostname") != host:
        return _rechazar("dominio_distinto", request)
    if datos.get("action") != accion:
        return _rechazar("accion_distinta", request)
    return True
