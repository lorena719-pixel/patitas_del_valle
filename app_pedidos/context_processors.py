from . import carrito


def carrito_contexto(request):
    return {
        "carrito_total_unidades": carrito.total_unidades(request),
    }