from django.conf import settings
from django.db import models
from django.core.validators import RegexValidator, MaxValueValidator


class Perfil(models.Model):
    """Datos adicionales del cliente. Se une 1 a 1 con el usuario de Django."""

    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="perfil")
    telefono = models.CharField(max_length=15, blank=True, validators=[RegexValidator(r"\A[0-9]{7,15}\Z", "El teléfono debe contener entre 7 y 15 números.")], verbose_name="Teléfono")
    direccion = models.CharField(max_length=200, blank=True, verbose_name="Dirección")
    barrio = models.CharField(max_length=80, blank=True)
    correo_confirmado = models.EmailField(blank=True, editable=False)

    def __str__(self):
        return f"Perfil de {self.usuario.username}"


class Mascota(models.Model):
    ESPECIES = [
        ("PERRO", "Perro"),
        ("GATO", "Gato"),
        ("OTRA", "Otra"),
    ]

    propietario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="mascotas")
    nombre = models.CharField(max_length=60)
    especie = models.CharField(max_length=5, choices=ESPECIES, default="PERRO")
    raza = models.CharField(max_length=60, blank=True)
    edad_anios = models.PositiveSmallIntegerField(default=1, validators=[MaxValueValidator(40)], verbose_name="Edad (años)")

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(edad_anios__gte=0, edad_anios__lte=40), name="mascota_edad_valida")]

    def __str__(self):
        return f"{self.nombre} ({self.get_especie_display()})"



class VerificacionCorreo(models.Model):
    # Antes de confirmar el registro todavía no hay cuenta.
    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True)
    alta = models.JSONField(default=dict, editable=False)
    identificador = models.CharField(max_length=64, unique=True)
    firma = models.CharField(max_length=64)
    correo = models.EmailField()
    expira = models.DateTimeField()
    intentos = models.PositiveSmallIntegerField(default=0)


class LimiteSeguridad(models.Model):
    clave = models.CharField(max_length=64, primary_key=True)
    ventana = models.DateTimeField()
    intentos = models.PositiveIntegerField(default=0)
