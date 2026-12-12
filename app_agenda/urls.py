from django.urls import path

from . import views


urlpatterns = [
    path("", views.mis_citas, name="mis_citas"),
    path("reservar/", views.reservar_cita, name="reservar_cita"),
]