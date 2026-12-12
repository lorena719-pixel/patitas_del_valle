from django.contrib import admin
from django.utils.html import format_html

from .models import Categoria, Producto, Servicio


STOCK_MINIMO = 5


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "descripcion")
    search_fields = ("nombre",)


@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = (
        "nombre",
        "categoria",
        "precio",
        "stock",
        "alerta_inventario",
        "disponible",
    )
    list_filter = ("categoria", "disponible")
    search_fields = ("nombre", "descripcion")
    list_editable = ("precio", "stock", "disponible")

    @admin.display(description="Alerta de inventario", ordering="stock")
    def alerta_inventario(self, producto):
        if producto.stock == 0:
            return format_html(
                '<strong style="color: #b02a37;">Agotado</strong>'
            )

        if producto.stock < STOCK_MINIMO:
            return format_html(
                '<strong style="color: #b35c00;">Bajo: {} unidades</strong>',
                producto.stock,
            )

        return format_html(
            '<span style="color: #26734d;">Suficiente</span>'
        )


@admin.register(Servicio)
class ServicioAdmin(admin.ModelAdmin):
    list_display = ("nombre", "tipo", "precio", "duracion_minutos", "activo")
    list_filter = ("tipo", "activo")
    search_fields = ("nombre", "descripcion")
    list_editable = ("precio", "activo")