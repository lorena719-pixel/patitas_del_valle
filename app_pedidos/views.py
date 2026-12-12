from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from app_catalogo.models import Producto

from . import carrito


def ver_carrito(request):
    productos, total = carrito.resumen(request)

    return render(
        request,
        "app_pedidos/carrito.html",
        {
            "productos_carrito": productos,
            "total_carrito": total,
        },
    )


@require_POST
def agregar_al_carrito(request, producto_id):
    producto = get_object_or_404(
        Producto,
        pk=producto_id,
        disponible=True,
    )

    if producto.stock <= 0:
        messages.warning(request, "Este producto está agotado.")
        return redirect("lista_productos")

    carrito.aumentar(request, producto.id, 1)
    messages.success(request, f"{producto.nombre} se agregó al carrito.")
    return redirect("ver_carrito")


@require_POST
def actualizar_carrito(request, producto_id):
    producto = get_object_or_404(
        Producto,
        pk=producto_id,
        disponible=True,
    )

    try:
        cantidad = int(request.POST.get("cantidad", "1"))
    except (TypeError, ValueError):
        cantidad = 1

    if cantidad <= 0:
        carrito.retirar(request, producto_id)
        messages.info(request, "Producto retirado del carrito.")
    elif cantidad > producto.stock:
        carrito.definir(request, producto_id, producto.stock)
        messages.warning(
            request,
            f"Solo hay {producto.stock} unidades disponibles; "
            "actualizamos la cantidad del carrito.",
        )
    else:
        carrito.definir(request, producto_id, cantidad)
        messages.success(request, "Se actualizó la cantidad.")

    return redirect("ver_carrito")


@require_POST
def quitar_del_carrito(request, producto_id):
    carrito.retirar(request, producto_id)
    messages.info(request, "Producto retirado del carrito.")
    return redirect("ver_carrito")