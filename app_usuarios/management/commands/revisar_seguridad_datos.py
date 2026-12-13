"""Comprobación de solo lectura, utilizable antes de las migraciones 2.0."""
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db.models import Count, Q
from django.db.models.functions import Lower
from app_catalogo.models import Producto, Servicio
from app_pedidos.models import Pedido, DetallePedido
from app_usuarios.models import Mascota


class Command(BaseCommand):
    help = 'Cuenta registros incompatibles con las nuevas restricciones, sin mostrar datos personales ni modificar la base.'

    def handle(self, *args, **options):
        def duplicados(campo, qs):
            return qs.annotate(normalizado=Lower(campo)).values('normalizado').annotate(n=Count('pk')).filter(n__gt=1).count()
        bloqueos = {
            'Grupos de correos duplicados': duplicados('email', User.objects.exclude(email='')),
            'Grupos de nombres de usuario duplicados': duplicados('username', User.objects.all()),
            'Productos con precio o stock incorrecto': Producto.objects.filter(Q(precio__lte=0) | Q(stock__lt=0)).count(),
            'Servicios con precio o duración incorrectos': Servicio.objects.filter(Q(precio__lte=0) | Q(duracion_minutos__lt=1) | Q(duracion_minutos__gt=540)).count(),
            'Pedidos con total negativo': Pedido.objects.filter(total__lt=0).count(),
            'Detalles con precio o cantidad incorrectos': DetallePedido.objects.filter(Q(cantidad__lt=1) | Q(precio_unitario__lte=0)).count(),
            'Mascotas con edad incorrecta': Mascota.objects.filter(Q(edad_anios__lt=0) | Q(edad_anios__gt=40)).count(),
        }
        for nombre, total in bloqueos.items():
            self.stdout.write(f'{nombre}: {total}')
        self.stdout.write(f'Usuarios sin correo (requieren correo para usar códigos): {User.objects.filter(email="").count()}')
        self.stdout.write(f'Administradores activos sin correo: {User.objects.filter(is_staff=True, is_active=True, email="").count()}')
        if any(bloqueos.values()):
            raise CommandError('Corrija los registros indicados tras respaldar la base. No se modificó ningún dato.')
        self.stdout.write(self.style.SUCCESS('No se encontraron registros incompatibles con las nuevas restricciones.'))
