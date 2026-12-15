from django.conf import settings
from django.http import HttpResponse, HttpResponseBadRequest
from django.utils.deprecation import MiddlewareMixin
from django.views.decorators.cache import never_cache


def sin_cache(get_response):
    # Todas las páginas comparten un menú con información de la sesión.
    # WhiteNoise sirve los archivos estáticos antes de llegar aquí.
    # le pedimos al navegador que no guarde una copia de la respuesta
    return never_cache(get_response)


class ControlIngreso(MiddlewareMixin):
    # limitamos los intentos de ingreso tanto en la tienda como en el panel

    def process_view(self, request, view_func, view_args, view_kwargs):
        if request.method != "POST":
            return
        if any("\x00" in valor for _, valores in request.POST.lists() for valor in valores):
            return HttpResponseBadRequest("Hay caracteres no válidos en el formulario.")
        vista = request.resolver_match.view_name
        if vista in ("registro", "login", "password_reset", "verificar_correo", "admin:login"):
            if any(len(valores) != 1 for _, valores in request.POST.lists()):
                return HttpResponseBadRequest("Hay campos repetidos. Vuelva al formulario.")
        if vista in ("registro", "login", "password_reset", "admin:login"):
            from app_usuarios.antibot import mensaje_para, validar_desafio
            from app_usuarios.seguridad import permitir
            ip = request.META.get("REMOTE_ADDR", "")
            if not permitir("formularios-ip", ip, 180):
                return HttpResponse("Demasiadas solicitudes. Espere 15 minutos.", status=429)
            if not validar_desafio(request, "panel" if vista == "admin:login" else vista):
                return HttpResponse(mensaje_para(request), status=403)
        if vista == "admin:login" or (vista == "login" and not settings.VERIFICAR_CORREO):
            from app_usuarios.seguridad import permitir
            from unicodedata import normalize
            nombre = normalize("NFKC", request.POST.get("username", "").strip()).casefold()
            ip = request.META.get("REMOTE_ADDR", "")
            if not permitir("login-ip", ip, 120) or (nombre and not permitir("login-usuario", nombre, 10)):
                return HttpResponse("Demasiados intentos. Espere 15 minutos.", status=429)
