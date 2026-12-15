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


def validar_cita(servicios, mascota, fecha_texto, hora_texto):
    errores = []

    if isinstance(servicios, Servicio):
        servicios = [servicios]
    else:
        servicios = list(servicios)

    if mascota is None:
        errores.append("Selecciona una de tus mascotas.")

    if not servicios:
        errores.append("Selecciona uno o más servicios disponibles.")

    try:
        fecha = datetime.strptime(fecha_texto, "%Y-%m-%d").date()
        hora = datetime.strptime(hora_texto, "%H:%M").time()
        fecha_hora = datetime.combine(fecha, hora)
    except (TypeError, ValueError):
        errores.append("Indica una fecha y una hora válidas.")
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

    if servicios:
        horario_ocupado = Cita.objects.filter(
            fecha_hora=fecha_hora,
            estado__in=("SOLICITADA", "CONFIRMADA"),
        ).filter(servicios__in=servicios).exists()

        if horario_ocupado:
            errores.append(
                "Ese horario ya está reservado para uno de los servicios seleccionados."
            )

    return fecha_hora, errores


@login_required
def reservar_cita(request):
    mascotas = Mascota.objects.filter(
        propietario=request.user,
    ).order_by("nombre")

    servicios = Servicio.objects.filter(
        activo=True,
    ).order_by("tipo", "nombre")

    servicios_seleccionados = request.POST.getlist("servicios")
    if not servicios_seleccionados and request.POST.get("servicio"):
        # Acepta envíos antiguos de una sola opción durante la transición.
        servicios_seleccionados = [request.POST["servicio"]]

    contexto = {
        "mascotas": mascotas,
        "servicios": servicios,
        "fecha": request.POST.get("fecha", ""),
        "hora": request.POST.get("hora", ""),
        "observaciones": request.POST.get("observaciones", ""),
        "mascota_seleccionada": request.POST.get("mascota", ""),
        "servicios_seleccionados": servicios_seleccionados,
        "errores": [],
    }

    if request.method == "GET":
        return render(request, "app_agenda/reservar_cita.html", contexto)

    mascota = mascotas.filter(
        pk=request.POST.get("mascota"),
    ).first()

    servicios_seleccionados = list(dict.fromkeys(servicios_seleccionados))
    servicios_elegidos = list(
        servicios.filter(pk__in=servicios_seleccionados)
    )

    fecha_hora, errores = validar_cita(
        servicios_elegidos,
        mascota,
        contexto["fecha"],
        contexto["hora"],
    )

    if len(servicios_elegidos) != len(servicios_seleccionados):
        errores.append("Selecciona solo servicios disponibles.")

    if errores:
        contexto["errores"] = errores
        return render(request, "app_agenda/reservar_cita.html", contexto)

    cita = Cita.objects.create(
        cliente=request.user,
        mascota=mascota,
        fecha_hora=fecha_hora,
        observaciones=contexto["observaciones"].strip()[:200],
    )
    cita.servicios.set(servicios_elegidos)

    messages.success(request, "Tu solicitud de cita quedó registrada.")
    return redirect("mis_citas")


@login_required
def mis_citas(request):
    citas = (
        Cita.objects
        .filter(cliente=request.user)
        .select_related("mascota")
        .prefetch_related("servicios")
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