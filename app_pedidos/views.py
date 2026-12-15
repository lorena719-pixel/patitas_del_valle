from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from app_catalogo.models import Producto

from . import carrito
from .models import DetallePedido, Pedido


CANTIDADES_INVALIDAS_KEY = "carrito_cantidades_invalidas"


def _ids_cantidad_invalida(request, lineas=None):
    ids = {
        str(producto_id)
        for producto_id in request.session.get(CANTIDADES_INVALIDAS_KEY, [])
    }
    if lineas is not None:
        ids_en_carrito = set ()

        for linea in lineas:
            producto = linea["producto"]
            producto_id = str(producto.id)
            ids_en_carrito.add(producto_id)

            try:
                cantidad = int(linea["cantidad"])
            except (TypeError, ValueError):
                cantidad = 0

            if cantidad < 1 or cantidad > producto.stock:
                ids.add(producto_id)

        ids &= ids_en_carrito
        request.session[CANTIDADES_INVALIDAS_KEY] = sorted(ids)

    return ids

def _marcar_cantidad_invalida(request, producto_id):
    ids = _ids_cantidad_invalida(request)
    ids.add(str(producto_id))
    request.session[CANTIDADES_INVALIDAS_KEY] = sorted(ids)


def _limpiar_cantidad_invalida(request, producto_id):
    ids = _ids_cantidad_invalida(request)
    ids.discard(str(producto_id))
    request.session[CANTIDADES_INVALIDAS_KEY] = sorted(ids)


def ver_carrito(request):
    productos, total = carrito.resumen(request)
    cantidades_invalidas = _ids_cantidad_invalida(request, productos)

    return render(
        request,
        "app_pedidos/carrito.html",
        {
            "productos_carrito": productos,
            "total_carrito": total,
            "hay_cantidades_invalidas": bool(cantidades_invalidas),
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

    unidades_actuales = carrito.cantidad_actual(request, producto.id)

    if unidades_actuales >= producto.stock:
        messages.warning(
            request,
            f"Solo hay {producto.stock} unidades disponibles.",
        )
        return redirect("ver_carrito")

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
        _marcar_cantidad_invalida(request, producto_id)
        messages.error(request, "Escribe una cantidad válida.")
        return redirect("ver_carrito")

    if cantidad < 1:
        _marcar_cantidad_invalida(request, producto_id)
        messages.error(
            request,
            "La cantidad debe ser mayor que cero. "
            "Usa el botón Quitar para retirar el producto.",
        )
        return redirect("ver_carrito")

    if cantidad > producto.stock:
        carrito.definir(request, producto_id, producto.stock)
        _limpiar_cantidad_invalida(request, producto_id)
        messages.warning(
            request,
            f"Solo hay {producto.stock} unidades disponibles; "
            "actualizamos la cantidad del carrito.",
        )
    else:
        carrito.definir(request, producto_id, cantidad)
        _limpiar_cantidad_invalida(request, producto_id)
        messages.success(request, "Se actualizó la cantidad.")

    return redirect("ver_carrito")


@require_POST
def quitar_del_carrito(request, producto_id):
    carrito.retirar(request, producto_id)
    _limpiar_cantidad_invalida(request, producto_id)
    messages.info(request, "Producto retirado del carrito.")
    return redirect("ver_carrito")


@login_required
def finalizar_pedido(request):
    lineas, total = carrito.resumen(request)

    if _ids_cantidad_invalida(request, lineas):
        messages.error(
            request,
            "No puedes continuar: corrige la cantidad del producto o quítalo del carrito.",
        )
        return redirect("ver_carrito")

    if not lineas:
        messages.warning(request, "Tu carrito está vacío.")
        return redirect("ver_carrito")

    contexto = {
        "lineas": lineas,
        "total": total,
        "metodos_pago": Pedido.METODOS_PAGO,
        "direccion": request.POST.get("direccion", ""),
        "notas": request.POST.get("notas", ""),
        "metodo_pago_seleccionado": request.POST.get(
            "metodo_pago",
            "CONTRAENTREGA",
        ),
    }

    if request.method == "GET":
        return render(
            request,
            "app_pedidos/confirmar_pedido.html",
            contexto,
        )

    direccion = contexto["direccion"].strip()
    notas = contexto["notas"].strip()
    metodo_pago = contexto["metodo_pago_seleccionado"]

    if not direccion:
        messages.error(request, "Escribe la dirección de entrega.")
        return render(
            request,
            "app_pedidos/confirmar_pedido.html",
            contexto,
        )

    if metodo_pago not in dict(Pedido.METODOS_PAGO):
        messages.error(request, "Selecciona un método de pago válido.")
        return render(
            request,
            "app_pedidos/confirmar_pedido.html",
            contexto,
        )

    ids_productos = [linea["producto"].id for linea in lineas]

    with transaction.atomic():
        productos_bloqueados = {
            producto.id: producto
            for producto in Producto.objects.select_for_update().filter(
                id__in=ids_productos,
                disponible=True,
            )
        }

        for linea in lineas:
            producto = productos_bloqueados.get(linea["producto"].id)

            if (
                linea["cantidad"] < 1
                or producto is None
                or producto.stock < linea["cantidad"]
            ):
                messages.error(
                    request,
                    "Un producto ya no está disponible en la cantidad "
                    "solicitada. Revisa tu carrito.",
                )
                return redirect("ver_carrito")

        total_actual = sum(
            (
                productos_bloqueados[linea["producto"].id].precio
                * linea["cantidad"]
                for linea in lineas
            ),
            start=0,
        )

        pedido = Pedido.objects.create(
            cliente=request.user,
            metodo_pago=metodo_pago,
            direccion_envio=direccion,
            notas=notas,
            total=total_actual,
        )

        for linea in lineas:
            producto = productos_bloqueados[linea["producto"].id]
            cantidad = linea["cantidad"]

            DetallePedido.objects.create(
                pedido=pedido,
                producto=producto,
                nombre_producto=producto.nombre,
                precio_unitario=producto.precio,
                cantidad=cantidad,
            )

            producto.stock -= cantidad
            producto.save(update_fields=["stock"])

    carrito.limpiar(request)
    messages.success(request, f"Tu pedido #{pedido.id} quedó registrado.")
    return redirect("mis_pedidos")


@login_required
def mis_pedidos(request):
    pedidos = (
        Pedido.objects
        .filter(cliente=request.user)
        .prefetch_related("detalles")
    )

    return render(
        request,
        "app_pedidos/mis_pedidos.html",
        {"pedidos": pedidos},
    )
