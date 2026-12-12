from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login as iniciar_sesion_django
from django.contrib.auth import logout as cerrar_sesion_django
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .models import Perfil
from .permisos import asegurar_roles


CAMPOS_FORMULARIO = (
    "username",
    "first_name",
    "last_name",
    "email",
    "telefono",
    "direccion",
    "barrio",
)


def validar_registro(datos, clave, confirmacion):
    Usuario = get_user_model()
    errores = []

    nombre_usuario = datos["username"]
    correo = datos["email"]

    if not nombre_usuario:
        errores.append("El nombre de usuario es obligatorio.")
    elif len(nombre_usuario) > 150:
        errores.append("El nombre de usuario no puede superar los 150 caracteres.")
    elif Usuario.objects.filter(username__iexact=nombre_usuario).exists():
        errores.append("Ese nombre de usuario ya está en uso.")

    if not datos["first_name"]:
        errores.append("El nombre es obligatorio.")

    try:
        validate_email(correo)
    except ValidationError:
        errores.append("Escribe un correo electrónico válido.")
    else:
        if Usuario.objects.filter(email__iexact=correo).exists():
            errores.append("Ya existe una cuenta con ese correo electrónico.")

    telefono = datos["telefono"]
    if telefono and not telefono.isdigit():
        errores.append("El teléfono debe contener solo números.")

    if clave != confirmacion:
        errores.append("Las contraseñas no coinciden.")
    else:
        usuario_provisional = Usuario(
            username=nombre_usuario,
            first_name=datos["first_name"],
            last_name=datos["last_name"],
            email=correo,
        )
        try:
            validate_password(clave, user=usuario_provisional)
        except ValidationError as error:
            errores.extend(error.messages)

    return errores


def registro(request):
    if request.user.is_authenticated:
        return redirect("inicio")

    datos = {campo: "" for campo in CAMPOS_FORMULARIO}
    errores = []

    if request.method == "POST":
        datos = {
            campo: request.POST.get(campo, "").strip()
            for campo in CAMPOS_FORMULARIO
        }
        clave = request.POST.get("password", "")
        confirmacion = request.POST.get("password2", "")
        errores = validar_registro(datos, clave, confirmacion)

        if not errores:
            Usuario = get_user_model()

            with transaction.atomic():
                usuario = Usuario.objects.create_user(
                    username=datos["username"],
                    first_name=datos["first_name"],
                    last_name=datos["last_name"],
                    email=datos["email"],
                    password=clave,
                )
                Perfil.objects.create(
                    usuario=usuario,
                    telefono=datos["telefono"],
                    direccion=datos["direccion"],
                    barrio=datos["barrio"],
                )
                grupo_cliente, _ = asegurar_roles()
                usuario.groups.add(grupo_cliente)

            iniciar_sesion_django(request, usuario)
            messages.success(request, f"¡Bienvenido(a), {usuario.first_name}!")
            return redirect("inicio")

    return render(
        request,
        "app_usuarios/registro.html",
        {"errores": errores, "datos": datos},
    )


def iniciar_sesion(request):
    if request.user.is_authenticated:
        return redirect("inicio")

    destino = request.POST.get("next") or request.GET.get("next", "")
    error = ""

    if request.method == "POST":
        usuario = authenticate(
            request,
            username=request.POST.get("username", "").strip(),
            password=request.POST.get("password", ""),
        )

        if usuario is None:
            error = "Usuario o contraseña incorrectos."
        else:
            iniciar_sesion_django(request, usuario)
            messages.success(request, "Has iniciado sesión correctamente.")

            destino_valido = url_has_allowed_host_and_scheme(
                destino,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            )
            if destino and destino_valido:
                return redirect(destino)
            return redirect("inicio")

    return render(
        request,
        "app_usuarios/login.html",
        {"error": error, "siguiente": destino},
    )


@require_POST
def cerrar_sesion(request):
    cerrar_sesion_django(request)
    messages.info(request, "Has cerrado sesión.")
    return redirect("inicio")