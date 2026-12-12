from django.contrib import admin

from .models import Categoria, Producto, Servicio


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "descripcion")
    search_fields = ("nombre",)


@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = ("nombre", "categoria", "precio", "stock", "disponible")
    list_filter = ("categoria", "disponible")
    search_fields = ("nombre", "descripcion")
    list_editable = ("precio", "stock", "disponible")


@admin.register(Servicio)
class ServicioAdmin(admin.ModelAdmin):
    list_display = ("nombre", "tipo", "precio", "duracion_minutos", "activo")
    list_filter = ("tipo", "activo")
    search_fields = ("nombre", "descripcion")
    list_editable = ("precio", "activo")