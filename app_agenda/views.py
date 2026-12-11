from datetime import datetime, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from app_catalogo.models import Servicio
from app_usuarios.models import Mascota

from .models import Cita

HORA_APERTURA = 8      # primera cita: 8:00 a.m.
HORA_CIERRE = 17       # la última cita debe iniciar antes de las 5:00 p.m.
DIA_CERRADO = 6        # domingo (lunes=0 ... domingo=6)


def validar_cita(servicio, mascota, fecha_texto):
    """Devuelve (fecha_hora, errores). Si hay errores, fecha_hora es None."""
    errores = []

    if mascota is None:
        errores.append("Seleccione una de sus mascotas.")

    try:
        naive = datetime.strptime(fecha_texto, "%Y-%m-%dT%H:%M")
    except (TypeError, ValueError):
        errores.append("Indique una fecha y hora válidas.")
        return None, errores

    fecha_hora = timezone.make_aware(naive)

    if fecha_hora < timezone.now() + timedelta(hours=1):
        errores.append("La cita debe programarse con al menos una hora de anticipación.")
    if fecha_hora.weekday() == DIA_CERRADO:
        errores.append("No atendemos los domingos. Elija de lunes a sábado.")
    if not (HORA_APERTURA <= fecha_hora.hour < HORA_CIERRE):
        errores.append("El horario de atención es de 8:00 a.m. a 5:00 p.m.")
    if fecha_hora.minute not in (0, 30):
        errores.append("Las citas se programan en punto o y media (por ejemplo 9:00 o 9:30).")

    cupo_ocupado = not errores and (
        Cita.objects.filter(servicio=servicio, fecha_hora=fecha_hora).exclude(estado="CANCELADA").exists()
    )
    if cupo_ocupado:
        errores.append("Ese horario ya está reservado para este servicio. Elija otro.")

    return (None if errores else fecha_hora), errores


@login_required
def agendar(request, servicio_id):
    servicio = get_object_or_404(Servicio, id=servicio_id, activo=True)
    mascotas = Mascota.objects.filter(propietario=request.user)

    if not mascotas.exists():
        messages.warning(request, "Para agendar un servicio primero registre a su mascota.")
        return redirect("nueva_mascota")

    errores = []
    datos = {"mascota": "", "fecha_hora": "", "observaciones": ""}

    if request.method == "POST":
        datos = {
            "mascota": request.POST.get("mascota", ""),
            "fecha_hora": request.POST.get("fecha_hora", ""),
            "observaciones": request.POST.get("observaciones", "").strip(),
        }
        mascota = mascotas.filter(id=datos["mascota"]).first() if datos["mascota"].isdigit() else None
        fecha_hora, errores = validar_cita(servicio, mascota, datos["fecha_hora"])
        if len(datos["observaciones"]) > 200:
            errores.append("Las observaciones no pueden superar 200 caracteres.")

        if not errores:
            try:
                with transaction.atomic():
                    Cita.objects.create(
                        cliente=request.user,
                        mascota=mascota,
                        servicio=servicio,
                        fecha_hora=fecha_hora,
                        observaciones=datos["observaciones"],
                    )
            except IntegrityError:
                if not Cita.objects.filter(servicio=servicio, fecha_hora=fecha_hora).exclude(
                    estado="CANCELADA"
                ).exists():
                    raise
                errores.append("Ese horario ya está reservado para este servicio. Elija otro.")
            else:
                messages.success(request, "Su cita fue solicitada. Le confirmaremos pronto.")
                return redirect("mis_citas")

    contexto = {"servicio": servicio, "mascotas": mascotas, "datos": datos, "errores": errores}
    return render(request, "app_agenda/agendar.html", contexto)


@login_required
def mis_citas(request):
    citas = Cita.objects.filter(cliente=request.user).select_related("servicio", "mascota")
    return render(request, "app_agenda/mis_citas.html", {"citas": citas})


@login_required
@require_POST
def cancelar_cita(request, id):
    cita = get_object_or_404(Cita, id=id, cliente=request.user)
    cancelada = Cita.objects.filter(pk=cita.pk, estado__in=("SOLICITADA", "CONFIRMADA")).update(
        estado="CANCELADA"
    )
    if cancelada:
        messages.info(request, "La cita fue cancelada.")
    else:
        messages.error(request, "Esta cita ya no se puede cancelar.")
    return redirect("mis_citas")
