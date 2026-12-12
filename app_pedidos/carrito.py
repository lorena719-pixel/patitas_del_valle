from decimal import Decimal

from app_catalogo.models import Producto


LLAVE_CARRITO = "carrito"


def _contenido(request):
    datos = request.session.get(LLAVE_CARRITO, {})

    if not isinstance(datos, dict):
        return {}

    contenido_limpio = {}

    for id_producto, cantidad in datos.items():
        try:
            id_numero = int(id_producto)
            unidades = int(cantidad)
        except (TypeError, ValueError):
            continue

        if id_numero > 0 and unidades > 0:
            contenido_limpio[str(id_numero)] = unidades

    return contenido_limpio


def _guardar(request, datos):
    request.session[LLAVE_CARRITO] = datos
    request.session.modified = True


def cantidad_actual(request, id_producto):
    contenido = _contenido(request)
    return contenido.get(str(id_producto), 0)


def aumentar(request, id_producto, unidades=1):
    contenido = _contenido(request)
    llave = str(id_producto)

    try:
        unidades = int(unidades)
    except (TypeError, ValueError):
        return

    if unidades <= 0:
        return

    contenido[llave] = contenido.get(llave, 0) + unidades
    _guardar(request, contenido)


def definir(request, id_producto, unidades):
    contenido = _contenido(request)
    llave = str(id_producto)

    try:
        unidades = int(unidades)
    except (TypeError, ValueError):
        unidades = 0

    if unidades <= 0:
        contenido.pop(llave, None)
    else:
        contenido[llave] = unidades

    _guardar(request, contenido)


def retirar(request, id_producto):
    definir(request, id_producto, 0)


def limpiar(request):
    _guardar(request, {})


def total_unidades(request):
    return sum(_contenido(request).values())


def resumen(request):
    contenido = _contenido(request)
    ids_productos = [int(id_producto) for id_producto in contenido]

    productos = {
        producto.id: producto
        for producto in Producto.objects.filter(
            id__in=ids_productos,
            disponible=True,
        )
    }

    lineas = []
    contenido_actualizado = {}
    total = Decimal("0.00")

    for id_producto, cantidad in contenido.items():
        producto = productos.get(int(id_producto))

        if producto is None:
            continue

        subtotal = producto.precio * cantidad
        lineas.append({
            "producto": producto,
            "cantidad": cantidad,
            "subtotal": subtotal,
        })

        contenido_actualizado[id_producto] = cantidad
        total += subtotal

    if contenido_actualizado != contenido:
        _guardar(request, contenido_actualizado)

    return lineas, total


def convertir_entero(valor, predeterminado=1):
    try:
        return int(valor)
    except (TypeError, ValueError):
        return predeterminado