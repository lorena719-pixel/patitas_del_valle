from datetime import datetime

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from app_catalogo.models import Servicio
from app_usuarios.models import Mascota

from .models import Cita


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
    }

    if request.method == "GET":
        return render(request, "app_agenda/reservar_cita.html", contexto)

    fecha_texto = contexto["fecha_hora"]

    try:
        fecha_hora = datetime.fromisoformat(fecha_texto)
        if timezone.is_naive(fecha_hora):
            fecha_hora = timezone.make_aware(fecha_hora)
    except (TypeError, ValueError):
        messages.error(request, "Selecciona una fecha y hora válidas.")
        return render(request, "app_agenda/reservar_cita.html", contexto)

    if fecha_hora <= timezone.now():
        messages.error(request, "La cita debe programarse para una fecha futura.")
        return render(request, "app_agenda/reservar_cita.html", contexto)

    mascota = get_object_or_404(
        Mascota,
        pk=request.POST.get("mascota"),
        propietario=request.user,
    )

    servicio = get_object_or_404(
        Servicio,
        pk=request.POST.get("servicio"),
        activo=True,
    )

    observaciones = request.POST.get("observaciones", "").strip()[:200]

    Cita.objects.create(
        cliente=request.user,
        mascota=mascota,
        servicio=servicio,
        fecha_hora=fecha_hora,
        observaciones=observaciones,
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