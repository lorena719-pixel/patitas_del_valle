from django.contrib import admin

from .models import Cita


@admin.register(Cita)
class CitaAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "cliente",
        "mascota",
        "servicios_resumen",
        "fecha_hora",
        "estado",
    )
    list_display_links = ("id",)
    list_editable = ("estado",)
    list_filter = ("estado", "servicios", "fecha_hora")
    search_fields = (
        "cliente__username",
        "mascota__nombre",
        "servicios__nombre",
    )
    readonly_fields = ("creada_en",)
    date_hierarchy = "fecha_hora"
    ordering = ("fecha_hora",)

    @admin.display(description="Servicios")
    def servicios_resumen(self, cita):
        return ", ".join(cita.servicios.values_list("nombre", flat=True))
