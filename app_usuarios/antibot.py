"""Validación del desafío en el servidor. La clave privada nunca se envía al navegador."""
import json
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from django.conf import settings
from http.client import HTTPException


def contexto(request):
    return {"turnstile_publica": settings.TURNSTILE_SITE_KEY}


def validar_desafio(request, accion):
    if request.POST.get("sitio_contacto"):
        return False
    if not (settings.TURNSTILE_SITE_KEY or settings.TURNSTILE_SECRET_KEY):
        return settings.DEBUG or not settings.IS_RENDER
    token = request.POST.get("cf-turnstile-response", "")
    if not (settings.TURNSTILE_SITE_KEY and settings.TURNSTILE_SECRET_KEY and 0 < len(token) <= 2048):
        return False
    cuerpo = urlencode({"secret": settings.TURNSTILE_SECRET_KEY, "response": token}).encode()
    peticion = Request("https://challenges.cloudflare.com/turnstile/v0/siteverify", data=cuerpo)
    try:
        with urlopen(peticion, timeout=5) as respuesta:
            datos = json.loads(respuesta.read(16384))
    except (OSError, ValueError, HTTPException):
        return False
    host = urlsplit("//" + request.get_host()).hostname
    return (isinstance(datos, dict) and datos.get("success") is True
            and datos.get("hostname") == host and datos.get("action") == accion)
