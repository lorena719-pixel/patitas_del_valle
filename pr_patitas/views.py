from django.shortcuts import render

from app_catalogo.models import Producto, Servicio


def inicio(request):
    productos_destacados = (
        Producto.objects.filter(disponible=True, stock__gt=0)
        .select_related("categoria")
        .order_by("nombre")[:4]
    )
    servicios_activos = (
        Servicio.objects.filter(activo=True)
        .order_by("tipo", "nombre")[:3]
    )

    return render(
        request,
        "inicio.html",
        {
            "destacados": productos_destacados,
            "servicios": servicios_activos,
        },
    )


def pagina_no_encontrada(request, exception):
    return render(request, "404.html", status=404)


def pagina_error_servidor(request):
    return render(request, "500.html", status=500)