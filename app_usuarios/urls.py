from django.urls import path

from . import views


urlpatterns = [
    path("registro/", views.registro, name="registro"),
    path("login/", views.iniciar_sesion, name="login"),
    path(
        "login/codigo/",
        views.verificar_codigo,
        name="verificar_codigo",
    ),
    path("logout/", views.cerrar_sesion, name="logout"),
    path("perfil/", views.perfil, name="perfil"),
    path("perfil/editar/", views.editar_perfil, name="editar_perfil"),
    path("mascotas/nueva/", views.nueva_mascota, name="nueva_mascota"),
]