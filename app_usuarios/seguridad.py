# los intentos se cuentan aunque la solicitud llegue a otro proceso
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.urls import reverse
from django.template.loader import render_to_string
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from .models import LimiteSeguridad, VerificacionCorreo


def firma(tipo, valor):
    return salted_hmac('patitas.' + tipo, valor, algorithm='sha256').hexdigest()


def permitir(tipo, valor, maximo, minutos=15):
    clave = firma('limite', f'{tipo}:{valor}')
    ahora = timezone.now()
    with transaction.atomic():
        fila, _ = LimiteSeguridad.objects.select_for_update().get_or_create(
            clave=clave, defaults={'ventana': ahora, 'intentos': 0})
        if fila.ventana <= ahora - timedelta(minutes=minutos):
            fila.ventana, fila.intentos = ahora, 0
        if fila.intentos >= maximo:
            return False
        fila.intentos += 1
        fila.save(update_fields=['ventana', 'intentos'])
    return True


def iniciar_verificacion(request, alta):
    # el codigo solo se envia si falta confirmar el registro
    correo = alta["email"]
    if not permitir("envio", correo.casefold(), 3):
        return False
    request.session.cycle_key()
    # al pedir otro codigo dejamos de usar el anterior
    anterior = request.session.pop("verificacion", None)
    if anterior:
        VerificacionCorreo.objects.filter(identificador=anterior["id"]).delete()
    identificador = secrets.token_hex(32)
    codigo = f"{secrets.randbelow(1000000):06d}"
    campos = dict(identificador=identificador, firma=firma("codigo", identificador + codigo),
                  correo=correo, expira=timezone.now() + timedelta(minutes=5), intentos=0)
    VerificacionCorreo.objects.filter(usuario=None, expira__lte=timezone.now()).delete()
    VerificacionCorreo.objects.create(alta=alta, **campos)
    ruta = reverse("confirmar_alta")
    origen = settings.ORIGEN_PUBLICO
    pagina = origen + ruta if origen else request.build_absolute_uri(ruta)
    enlace = f"{pagina}#{identificador}.{firma('alta', identificador)}"
    asunto = "Confirma tu cuenta"
    contexto = {"codigo": codigo, "enlace": enlace, "titulo": asunto}
    texto = f"Patitas del Valle — {asunto}. Tu código es {codigo}. Vence en 5 minutos."
    if enlace:
        texto += f"\nTambién puedes confirmar tu cuenta con este enlace:\n{enlace}\n"
    texto += "\nNo compartas este mensaje. Si no lo solicitaste, ignóralo."
    try:
        enviado = send_mail(
            asunto + " | Patitas del Valle", texto, settings.DEFAULT_FROM_EMAIL, [correo],
            # La consola de desarrollo muestra directamente el texto, sin el HTML codificado.
            html_message=(None if settings.EMAIL_BACKEND == "django.core.mail.backends.console.EmailBackend"
                          else render_to_string("app_usuarios/correo.html", contexto)),
            fail_silently=False,
        )
        if enviado != 1:
            raise RuntimeError('No se pudo enviar el mensaje')
    except Exception:
        # No mostrar respuestas del proveedor, datos personales ni códigos al navegador.
        VerificacionCorreo.objects.filter(identificador=identificador).delete()
        return False
    request.session['verificacion'] = {'id': identificador}
    return True


def comprobar_verificacion(request, codigo):
    pendiente = request.session.get('verificacion')
    if not pendiente:
        return None, 'Solicite un nuevo código desde el registro.'
    with transaction.atomic():
        # asi evitamos que dos solicitudes usen el mismo codigo
        fila = VerificacionCorreo.objects.select_for_update().filter(
            identificador=pendiente['id'], usuario=None).first()
        if not fila or fila.expira <= timezone.now() or fila.intentos >= 5:
            if fila:
                fila.delete()
            request.session.pop('verificacion', None)
            return None, 'El código venció o agotó sus intentos. Repita el registro.'
        if not fila.alta:
            request.session.pop('verificacion', None)
            return None, 'Repita el registro.'
        if not constant_time_compare(fila.firma, firma('codigo', fila.identificador + codigo)):
            fila.intentos += 1
            if fila.intentos >= 5:
                fila.delete()
                request.session.pop("verificacion", None)
                return None, "Se agotaron los intentos. Solicite otro código."
            fila.save(update_fields=['intentos'])
            return None, 'Código incorrecto. Tiene un máximo de 5 intentos.'
        usuario = crear_cliente(fila.alta, confirmado=True)
        fila.delete()
    request.session.pop('verificacion', None)
    return usuario, None


@transaction.atomic
def crear_cliente(datos, confirmado=False):
    from django.contrib.auth.models import Group
    from .models import Perfil
    from .permisos import ROL_CLIENTE

    usuario = get_user_model().objects.create(
        # la clave ya viene protegida desde el registro
        username=datos["username"], email=datos["email"], password=datos["hash"],
        first_name=datos["first_name"], last_name=datos["last_name"],
    )
    Perfil.objects.create(usuario=usuario, telefono=datos["telefono"],
                          direccion=datos["direccion"], barrio=datos["barrio"],
                          correo_confirmado=usuario.email if confirmado else "")
    cliente, _ = Group.objects.get_or_create(name=ROL_CLIENTE)
    usuario.groups.add(cliente)
    return usuario


@transaction.atomic
def confirmar_enlace(token):
    identificador, _, sello = token.partition(".")
    if len(identificador) != 64 or not constant_time_compare(sello, firma("alta", identificador)):
        return False
    fila = VerificacionCorreo.objects.select_for_update().filter(
        identificador=identificador, usuario=None, expira__gt=timezone.now(), intentos__lt=5,
    ).first()
    if not fila or not fila.alta:
        return False
    crear_cliente(fila.alta, confirmado=True)
    fila.delete()
    return True
