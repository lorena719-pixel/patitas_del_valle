from datetime import datetime, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from app_catalogo.models import Servicio
from app_usuarios.models import Mascota

from .models import Cita


HORA_APERTURA = 8
HORA_CIERRE = 17
ANTICIPACION_MINIMA = timedelta(hours=1)
MINUTOS_VALIDOS = (0, 30)


def validar_cita(servicio, mascota, fecha_texto):
    errores = []

    if mascota is None:
        errores.append("Selecciona una de tus mascotas.")

    if servicio is None:
        errores.append("Selecciona un servicio disponible.")

    try:
        fecha_hora = datetime.fromisoformat(fecha_texto)
    except (TypeError, ValueError):
        errores.append("Indica una fecha y hora válidas.")
        return None, errores

    if timezone.is_naive(fecha_hora):
        fecha_hora = timezone.make_aware(fecha_hora)

    fecha_local = timezone.localtime(fecha_hora)

    if fecha_local.weekday() == 6:
        errores.append("No atendemos los domingos.")

    if not HORA_APERTURA <= fecha_local.hour < HORA_CIERRE:
        errores.append("El horario de atención es de 8:00 a. m. a 5:00 p. m.")

    if (
        fecha_local.minute not in MINUTOS_VALIDOS
        or fecha_local.second != 0
        or fecha_local.microsecond != 0
    ):
        errores.append("Las citas se reservan en punto o y media.")

    if fecha_hora < timezone.now() + ANTICIPACION_MINIMA:
        errores.append("Solicita la cita con al menos una hora de anticipación.")

    if servicio is not None:
        horario_ocupado = Cita.objects.filter(
            servicio=servicio,
            fecha_hora=fecha_hora,
            estado__in=("SOLICITADA", "CONFIRMADA"),
        ).exists()

        if horario_ocupado:
            errores.append("Ese horario ya está reservado para este servicio.")

    return fecha_hora, errores


@login_required
def reservar_cita(request):
    mascotas = Mascota.objects.filter(
        propietario=request.user,
    ).order_by("nombre")

    servicios = Servicio.objects.filter(
        activo=True,
    ).order_by("tipo", "nombre")

    contexto = {
        "mascotas": mascotas,
        "servicios": servicios,
        "fecha_hora": request.POST.get("fecha_hora", ""),
        "observaciones": request.POST.get("observaciones", ""),
        "mascota_seleccionada": request.POST.get("mascota", ""),
        "servicio_seleccionado": request.POST.get("servicio", ""),
        "errores": [],
    }

    if request.method == "GET":
        return render(request, "app_agenda/reservar_cita.html", contexto)

    mascota = mascotas.filter(
        pk=request.POST.get("mascota"),
    ).first()

    servicio = servicios.filter(
        pk=request.POST.get("servicio"),
    ).first()

    fecha_hora, errores = validar_cita(
        servicio,
        mascota,
        contexto["fecha_hora"],
    )

    if errores:
        contexto["errores"] = errores
        return render(request, "app_agenda/reservar_cita.html", contexto)

    Cita.objects.create(
        cliente=request.user,
        mascota=mascota,
        servicio=servicio,
        fecha_hora=fecha_hora,
        observaciones=contexto["observaciones"].strip()[:200],
    )

    messages.success(request, "Tu solicitud de cita quedó registrada.")
    return redirect("mis_citas")


@login_required
def mis_citas(request):
    citas = (
        Cita.objects
        .filter(cliente=request.user)
        .select_related("mascota", "servicio")
    )

    return render(
        request,
        "app_agenda/mis_citas.html",
        {"citas": citas},
    )


@login_required
@require_POST
def cancelar_cita(request, cita_id):
    cita = get_object_or_404(
        Cita,
        pk=cita_id,
        cliente=request.user,
    )

    if cita.estado == "CANCELADA":
        messages.info(request, "Esta cita ya estaba cancelada.")
    elif cita.estado == "REALIZADA":
        messages.error(request, "No se puede cancelar una cita ya realizada.")
    else:
        cita.estado = "CANCELADA"
        cita.save(update_fields=["estado"])
        messages.success(request, "La cita fue cancelada.")

    return redirect("mis_citas")