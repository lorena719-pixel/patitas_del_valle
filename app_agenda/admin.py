from django.contrib import admin

from .models import Cita


@admin.register(Cita)
class CitaAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "cliente",
        "mascota",
        "servicio",
        "fecha_hora",
        "estado",
    )
    list_display_links = ("id",)
    list_editable = ("estado",)
    list_filter = ("estado", "servicio", "fecha_hora")
    search_fields = (
        "cliente__username",
        "mascota__nombre",
        "servicio__nombre",
    )
    readonly_fields = ("creada_en",)
    date_hierarchy = "fecha_hora"
    ordering = ("fecha_hora",)