from django.conf import settings
from django.db import models

from app_catalogo.models import Servicio
from app_usuarios.models import Mascota


class Cita(models.Model):
    ESTADOS = [
        ("SOLICITADA", "Solicitada"),
        ("CONFIRMADA", "Confirmada"),
        ("REALIZADA", "Realizada"),
        ("CANCELADA", "Cancelada"),
    ]

    cliente = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="citas",
    )
    mascota = models.ForeignKey(Mascota, on_delete=models.CASCADE)
    servicios = models.ManyToManyField(
        Servicio,
        related_name="citas",
    )
    fecha_hora = models.DateTimeField(verbose_name="Fecha y hora")
    estado = models.CharField(
        max_length=10,
        choices=ESTADOS,
        default="SOLICITADA",
    )
    observaciones = models.CharField(max_length=200, blank=True)
    creada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["fecha_hora"]

    def __str__(self):
        nombres_servicios = ", ".join(
            self.servicios.values_list("nombre", flat=True)
        )
        return (
            f"{nombres_servicios} - {self.mascota.nombre} - "
            f"{self.fecha_hora:%d/%m/%Y %H:%M}"
        )

    @property
    def total_servicios(self):
        return sum(
            self.servicios.values_list("precio", flat=True),
            start=0,
        )
