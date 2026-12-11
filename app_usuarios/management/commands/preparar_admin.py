import os

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Crea una sola vez el superusuario inicial de las variables del servidor."

    def handle(self, *args, **options):
        usuario = os.environ.get("DJANGO_SUPERUSER_USERNAME", "").strip()
        correo = os.environ.get("DJANGO_SUPERUSER_EMAIL", "").strip()
        clave = os.environ.get("DJANGO_SUPERUSER_PASSWORD", "")

        if not any((usuario, correo, clave)):
            self.stdout.write("Creación de superusuario omitida.")
            return
        if not usuario:
            raise CommandError("Defina DJANGO_SUPERUSER_USERNAME para identificar al administrador.")

        modelo_usuario = get_user_model()
        existente = modelo_usuario.objects.filter(username=usuario).first()
        if existente is not None:
            self.verificar_admin(existente)
            return

        if not correo or not clave:
            raise CommandError("Defina DJANGO_SUPERUSER_EMAIL y DJANGO_SUPERUSER_PASSWORD para crear al administrador.")

        candidato = modelo_usuario(username=usuario, email=correo, is_staff=True, is_superuser=True)
        try:
            candidato.clean_fields(exclude=["password"])
            validate_password(clave, user=candidato)
        except ValidationError as error:
            raise CommandError(" ".join(error.messages)) from error

        admin, creado = modelo_usuario.objects.get_or_create(
            username=usuario,
            defaults={"email": correo, "password": make_password(clave), "is_staff": True, "is_superuser": True},
        )
        if creado:
            self.stdout.write(self.style.SUCCESS("Superusuario inicial creado."))
        else:
            self.verificar_admin(admin)

    def verificar_admin(self, usuario):
        if not (usuario.is_active and usuario.is_staff and usuario.is_superuser):
            raise CommandError("El nombre de usuario ya pertenece a una cuenta que no es un superusuario activo.")
        self.stdout.write("El superusuario inicial ya existe.")
