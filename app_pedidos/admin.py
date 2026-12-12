from django.contrib import admin

from .models import DetallePedido, Pedido


class DetallePedidoEnLinea(admin.TabularInline):
    model = DetallePedido
    extra = 0
    can_delete = False
    fields = (
        "producto",
        "nombre_producto",
        "precio_unitario",
        "cantidad",
        "subtotal",
    )
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Pedido)
class PedidoAdmin(admin.ModelAdmin):
    inlines = [DetallePedidoEnLinea]

    list_display = (
        "id",
        "cliente",
        "estado",
        "metodo_pago",
        "total",
        "creado_en",
    )
    list_display_links = ("id",)
    list_filter = ("estado", "metodo_pago", "creado_en")
    search_fields = (
        "cliente__username",
        "cliente__first_name",
        "cliente__last_name",
        "detalles__nombre_producto",
    )
    readonly_fields = (
        "cliente",
        "creado_en",
        "metodo_pago",
        "direccion_envio",
        "notas",
        "total",
    )
    ordering = ("-creado_en",)