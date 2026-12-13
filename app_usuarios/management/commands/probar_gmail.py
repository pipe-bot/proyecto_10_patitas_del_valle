from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email


class Command(BaseCommand):
    help = "Envía un único correo de prueba de Patitas del Valle a tu dirección."

    def handle(self, *args, **options):
        if settings.EMAIL_BACKEND != "pr_patitas.gmail_backend.GmailBackend":
            raise CommandError("Gmail no está activo. En desarrollo activa PATITAS_GMAIL_LOCAL=1.")
        destino = input("Escribe tu correo personal para recibir la prueba: ").strip()
        try:
            validate_email(destino)
        except ValidationError:
            raise CommandError("Dirección inválida. No se envió el mensaje.") from None
        try:
            enviados = send_mail(
                "Prueba de correo de Patitas del Valle",
                "¡Hola! Este mensaje comprueba el envío de correos desde Patitas del Valle. "
                "No necesitas responder ni introducir ningún código.",
                settings.DEFAULT_FROM_EMAIL, [destino],
            )
        except (OSError, ValueError) as error:
            raise CommandError(str(error)) from None
        if enviados != 1:
            raise CommandError("No se confirmó el envío.")
        self.stdout.write(self.style.SUCCESS("Gmail aceptó el mensaje. Revisa tu bandeja y spam."))
