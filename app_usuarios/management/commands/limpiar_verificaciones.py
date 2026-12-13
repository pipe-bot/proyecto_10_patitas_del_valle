from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from app_usuarios.models import LimiteSeguridad, VerificacionCorreo


class Command(BaseCommand):
    help = 'Elimina códigos vencidos y contadores de seguridad de más de un día.'

    def handle(self, *args, **options):
        ahora = timezone.now()
        codigos, _ = VerificacionCorreo.objects.filter(expira__lte=ahora).delete()
        limites, _ = LimiteSeguridad.objects.filter(ventana__lt=ahora-timedelta(days=1)).delete()
        self.stdout.write(f'Códigos: {codigos}; contadores: {limites}.')
