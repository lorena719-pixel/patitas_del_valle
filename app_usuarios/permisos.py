from functools import wraps

from django.contrib import messages
from django.contrib.auth.models import Group, Permission
from django.shortcuts import redirect


GRUPO_CLIENTE = "Cliente"
GRUPO_ADMIN = "Administrador"
APPS_NEGOCIO = (
    "app_usuarios",
    "app_catalogo",
    "app_pedidos",
    "app_agenda",
)


def asegurar_roles():
    cliente, _ = Group.objects.get_or_create(name=GRUPO_CLIENTE)
    administrador, _ = Group.objects.get_or_create(name=GRUPO_ADMIN)

    permisos_del_negocio = Permission.objects.filter(
        content_type__app_label__in=APPS_NEGOCIO
    )
    administrador.permissions.set(permisos_del_negocio)

    return cliente, administrador


def es_administrador(usuario):
    if not usuario.is_authenticated:
        return False

    pertenece_al_grupo = usuario.groups.filter(name=GRUPO_ADMIN).exists()
    return usuario.is_superuser or pertenece_al_grupo


def solo_administradores(vista):
    @wraps(vista)
    def vista_protegida(request, *args, **kwargs):
        if not es_administrador(request.user):
            messages.error(request, "Esta sección está reservada para administración.")
            return redirect("inicio")

        return vista(request, *args, **kwargs)

    return vista_protegida