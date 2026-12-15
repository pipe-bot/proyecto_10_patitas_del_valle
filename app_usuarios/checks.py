from email.utils import parseaddr
from django.conf import settings
from django.core.checks import Error, register
from django.core.exceptions import ValidationError
from django.core.validators import validate_email


@register(deploy=True)
def verificar_configuracion_correo(app_configs, **kwargs):
    # asi nos damos cuenta si falta configurar el correo antes de publicar
    if settings.DEBUG or not settings.VERIFICAR_CORREO:
        return []
    errores = []
    if settings.EMAIL_BACKEND == 'pr_patitas.gmail_backend.GmailBackend':
        if not all((settings.GMAIL_CLIENT_ID, settings.GMAIL_CLIENT_SECRET, settings.GMAIL_REFRESH_TOKEN)):
            errores.append(Error('Complete las tres variables de Gmail OAuth.', id='patitas.E005'))
    elif not settings.RESEND_API_KEY.strip():
        errores.append(Error('Configure RESEND_API_KEY antes del despliegue.', id='patitas.E001'))
    try:
        correo = parseaddr(settings.DEFAULT_FROM_EMAIL)[1]
        validate_email(correo)
        if correo.lower().endswith(('@localhost', '@resend.dev')):
            raise ValidationError('Remitente de desarrollo')
    except ValidationError:
        errores.append(Error('Configure DEFAULT_FROM_EMAIL con un remitente real autorizado.', id='patitas.E002'))
    return errores


@register(deploy=True)
def validar_proteccion(app_configs, **kwargs):
    errores = []
    if settings.IS_RENDER and not settings.VERIFICAR_CORREO:
        errores.append(Error("Active VERIFICAR_CORREO en Render.", id="patitas.E003"))
    if settings.IS_RENDER or settings.TURNSTILE_SITE_KEY or settings.TURNSTILE_SECRET_KEY:
        if not (settings.TURNSTILE_SITE_KEY and settings.TURNSTILE_SECRET_KEY):
            errores.append(Error("Configure las dos claves de Turnstile.", id="patitas.E004"))
    return errores
