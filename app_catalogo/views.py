from django.shortcuts import get_object_or_404, render

from .models import Categoria, Producto, Servicio


def lista_productos(request):
    productos = Producto.objects.filter(disponible=True).select_related("categoria")
    categorias = Categoria.objects.order_by("nombre")

    categoria_id = request.GET.get("categoria", "").strip()
    texto = request.GET.get("q", "").strip()

    if categoria_id.isdigit():
        productos = productos.filter(categoria_id=int(categoria_id))

    if texto:
        productos = productos.filter(nombre__icontains=texto)

    return render(
        request,
        "app_catalogo/productos.html",
        {
            "productos": productos.order_by("nombre"),
            "categorias": categorias,
            "categoria_id": categoria_id,
            "busqueda": texto,
        },
    )


def detalle_producto(request, id):
    producto = get_object_or_404(
        Producto,
        id=id,
        disponible=True,
    )
    return render(
        request,
        "app_catalogo/producto_detalle.html",
        {"producto": producto},
    )


def lista_servicios(request):
    servicios = Servicio.objects.filter(activo=True).order_by("tipo", "nombre")
    return render(
        request,
        "app_catalogo/servicios.html",
        {"servicios": servicios},
    )