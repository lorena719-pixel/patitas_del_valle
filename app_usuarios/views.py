import hashlib
import hmac
import json
import logging
import os
import secrets
import time
from urllib.request import Request, urlopen

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import (
    authenticate,
    get_user_model,
    login as iniciar_sesion_django,
)
from django.contrib.auth import logout as cerrar_sesion_django
from django.contrib.auth.decorators import login_required
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .models import Mascota, Perfil
from .permisos import asegurar_roles


logger = logging.getLogger(__name__)

CAMPOS_FORMULARIO = (
    "username",
    "first_name",
    "last_name",
    "email",
    "email_confirmacion",
    "telefono",
    "direccion",
    "barrio",
)


def enviar_correo_brevo(destinatario, asunto, mensaje):
    api_key = os.environ.get("BREVO_API_KEY", "")
    remitente = settings.DEFAULT_FROM_EMAIL

    if not api_key:
        raise RuntimeError("Falta configurar BREVO_API_KEY.")
    if not remitente:
        raise RuntimeError("Falta configurar el correo remitente.")

    datos = {
        "sender": {
            "name": "Patitas del Valle",
            "email": remitente,
        },
        "to": [{"email": destinatario}],
        "subject": asunto,
        "textContent": mensaje,
    }

    solicitud = Request(
        "https://api.brevo.com/v3/smtp/email",
        data=json.dumps(datos).encode("utf-8"),
        headers={
            "accept": "application/json",
            "api-key": api_key,
            "content-type": "application/json",
        },
        method="POST",
    )

    with urlopen(solicitud, timeout=20) as respuesta:
        if respuesta.status not in (200, 201, 202):
            raise RuntimeError("Brevo no aceptó el correo.")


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

    if not datos["last_name"]:
        errores.append("El apellido es obligatorio.")

    if not correo:
        errores.append("El correo electrónico es obligatorio.")
    else:
        try:
            validate_email(correo)
        except ValidationError:
            errores.append("Escribe un correo electrónico válido.")
        else:
            if Usuario.objects.filter(email__iexact=correo).exists():
                errores.append("Ya existe una cuenta con ese correo electrónico.")

    correo_confirmacion = datos["email_confirmacion"]
    if not correo_confirmacion:
        errores.append("Confirma tu correo electrónico.")
    elif correo and correo.casefold() != correo_confirmacion.casefold():
        errores.append("Los correos electrónicos no coinciden.")

    if not datos["telefono"]:
        errores.append("El teléfono es obligatorio.")
    elif not datos["telefono"].isdigit():
        errores.append("El teléfono debe contener solo números.")
    elif not 7 <= len(datos["telefono"]) <= 15:
        errores.append("El teléfono debe tener entre 7 y 15 números.")

    if not datos["direccion"]:
        errores.append("La dirección es obligatoria.")
    elif len(datos["direccion"]) > 200:
        errores.append("La dirección no puede superar 200 caracteres.")

    if not datos["barrio"]:
        errores.append("El barrio es obligatorio.")
    elif len(datos["barrio"]) > 80:
        errores.append("El barrio no puede superar 80 caracteres.")

    if not clave.strip():
        errores.append(
            "La contraseña es obligatoria y no puede contener solo espacios."
        )

    if not confirmacion.strip():
        errores.append("Confirma la contraseña.")

    if clave != confirmacion:
        errores.append("Las contraseñas no coinciden.")
    elif clave.strip():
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

            messages.success(
                request,
                "Cuenta creada. Inicia sesión para recibir el código en tu correo.",
            )
            return redirect("login")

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
        elif not usuario.email:
            error = "Tu cuenta no tiene un correo registrado."
        elif time.time() - request.session.get("ultimo_codigo_enviado", 0) < 60:
            error = "Espera un minuto antes de solicitar otro código."
        else:
            codigo = f"{secrets.randbelow(1_000_000):06d}"
            codigo_hash = hashlib.sha256(
                f"{settings.SECRET_KEY}:{codigo}".encode()
            ).hexdigest()

            request.session["codigo_login"] = {
                "usuario_id": usuario.pk,
                "hash": codigo_hash,
                "vence": int(time.time()) + 600,
                "intentos": 0,
                "backend": usuario.backend,
                "destino": destino,
            }

            try:
                enviar_correo_brevo(
                    usuario.email,
                    "Código para iniciar sesión · Patitas del Valle",
                    (
                        f"Tu código para iniciar sesión es: {codigo}\n\n"
                        "Vence en 10 minutos. No lo compartas."
                    ),
                )
            except Exception:
                logger.exception("Error al enviar el código de acceso con Brevo.")
                request.session.pop("codigo_login", None)
                error = (
                    "No pudimos enviar el código. Revisa la configuración "
                    "del correo e intenta de nuevo."
                )
            else:
                request.session["ultimo_codigo_enviado"] = int(time.time())
                return redirect("verificar_codigo")

    return render(
        request,
        "app_usuarios/login.html",
        {"error": error, "siguiente": destino},
    )


def verificar_codigo(request):
    pendiente = request.session.get("codigo_login")

    if not pendiente:
        messages.error(request, "Inicia sesión para solicitar un código.")
        return redirect("login")

    if time.time() > pendiente["vence"]:
        request.session.pop("codigo_login", None)
        messages.error(request, "El código venció. Inicia sesión para pedir otro.")
        return redirect("login")

    error = ""

    if request.method == "POST":
        codigo = request.POST.get("codigo", "").strip()
        codigo_hash = hashlib.sha256(
            f"{settings.SECRET_KEY}:{codigo}".encode()
        ).hexdigest()

        codigo_incorrecto = (
            not codigo.isdigit()
            or len(codigo) != 6
            or not hmac.compare_digest(codigo_hash, pendiente["hash"])
        )

        if codigo_incorrecto:
            pendiente["intentos"] += 1

            if pendiente["intentos"] >= 5:
                request.session.pop("codigo_login", None)
                messages.error(
                    request,
                    "Se agotaron los intentos. Inicia sesión para pedir otro código.",
                )
                return redirect("login")

            request.session["codigo_login"] = pendiente
            error = "El código no es válido. Revisa el correo e intenta otra vez."
        else:
            Usuario = get_user_model()
            usuario = Usuario.objects.filter(
                pk=pendiente["usuario_id"],
                is_active=True,
            ).first()

            request.session.pop("codigo_login", None)

            if usuario is None:
                messages.error(request, "No encontramos una cuenta activa.")
                return redirect("login")

            iniciar_sesion_django(
                request,
                usuario,
                backend=pendiente["backend"],
            )
            messages.success(request, "Has iniciado sesión correctamente.")

            destino = pendiente.get("destino", "")
            destino_seguro = url_has_allowed_host_and_scheme(
                destino,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            )

            if destino and destino_seguro:
                return redirect(destino)

            return redirect("inicio")

    return render(
        request,
        "app_usuarios/codigo_login.html",
        {"error": error},
    )


@require_POST
def cerrar_sesion(request):
    cerrar_sesion_django(request)
    messages.info(request, "Has cerrado sesión.")
    return redirect("inicio")


@login_required
def perfil(request):
    perfil_cliente, _ = Perfil.objects.get_or_create(usuario=request.user)
    mascotas = Mascota.objects.filter(
        propietario=request.user
    ).order_by("nombre")

    return render(
        request,
        "app_usuarios/perfil.html",
        {"perfil": perfil_cliente, "mascotas": mascotas},
    )


@login_required
def editar_perfil(request):
    perfil_cliente, _ = Perfil.objects.get_or_create(usuario=request.user)
    datos = {
        "telefono": perfil_cliente.telefono,
        "direccion": perfil_cliente.direccion,
        "barrio": perfil_cliente.barrio,
    }
    errores = []

    if request.method == "POST":
        datos = {
            campo: request.POST.get(campo, "").strip()
            for campo in ("telefono", "direccion", "barrio")
        }

        if not datos["telefono"].isdigit():
            errores.append("El teléfono debe contener solo números.")
        if len(datos["telefono"]) > 15:
            errores.append("El teléfono no puede superar 15 números.")

        if not datos["direccion"]:
            errores.append("Escribe tu dirección.")
        elif len(datos["direccion"]) > 200:
            errores.append("La dirección no puede superar 200 caracteres.")

        if not datos["barrio"]:
            errores.append("Escribe tu barrio.")
        elif len(datos["barrio"]) > 80:
            errores.append("El barrio no puede superar 80 caracteres.")

        if not errores:
            perfil_cliente.telefono = datos["telefono"]
            perfil_cliente.direccion = datos["direccion"]
            perfil_cliente.barrio = datos["barrio"]
            perfil_cliente.save(
                update_fields=["telefono", "direccion", "barrio"]
            )
            messages.success(request, "Tus datos de perfil se actualizaron.")
            return redirect("perfil")

    return render(
        request,
        "app_usuarios/perfil_editar.html",
        {"datos": datos, "errores": errores},
    )


@login_required
def nueva_mascota(request):
    datos = {
        "nombre": "",
        "especie": "PERRO",
        "raza": "",
        "edad_anios": "1",
    }
    errores = []

    if request.method == "POST":
        datos = {
            campo: request.POST.get(campo, "").strip()
            for campo in ("nombre", "especie", "raza", "edad_anios")
        }

        especies_validas = {
            codigo for codigo, _ in Mascota.ESPECIES
        }

        if not datos["nombre"]:
            errores.append("Escribe el nombre de la mascota.")
        if datos["especie"] not in especies_validas:
            errores.append("Selecciona una especie válida.")

        try:
            edad = int(datos["edad_anios"])
            if not 0 <= edad <= 40:
                errores.append("La edad debe estar entre 0 y 40 años.")
        except ValueError:
            edad = None
            errores.append("La edad debe ser un número entero.")

        if not errores:
            Mascota.objects.create(
                propietario=request.user,
                nombre=datos["nombre"],
                especie=datos["especie"],
                raza=datos["raza"],
                edad_anios=edad,
            )
            messages.success(request, "La mascota quedó registrada.")
            return redirect("perfil")

    return render(
        request,
        "app_usuarios/mascota_form.html",
        {
            "errores": errores,
            "datos": datos,
            "especies": Mascota.ESPECIES,
        },
    )