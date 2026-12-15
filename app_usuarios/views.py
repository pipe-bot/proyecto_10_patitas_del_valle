from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
import re
import unicodedata
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import User
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.db import IntegrityError
from .seguridad import confirmar_enlace, permitir, iniciar_verificacion, comprobar_verificacion, crear_cliente
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST, require_http_methods
from django.views.decorators.debug import sensitive_post_parameters
from django.contrib.auth.decorators import login_required
from .models import Mascota, Perfil


from .nombres import nombre_valido


CAMPOS_REGISTRO = ("username", "first_name", "last_name", "email", "email2", "telefono", "direccion", "barrio")


def validar_registro(datos, password, password2):
    # aca revisamos los datos antes de crear la cuenta
    # si la lista queda vacia el registro paso las validaciones
    errores = []
    etiquetas = dict(zip(CAMPOS_REGISTRO, (
        "Usuario", "Nombre", "Apellido", "Correo", "Confirmación del correo",
        "Teléfono", "Dirección", "Barrio",
    )))
    for campo, valor in datos.items():
        if not valor:
            errores.append(f"{etiquetas[campo]} es un campo obligatorio.")
            continue
        if any(unicodedata.category(c).startswith("C") or
               (c.isspace() and c != " ") for c in valor):
            errores.append(f"{etiquetas[campo]} contiene caracteres invisibles o no válidos.")
        elif campo in ("direccion", "barrio"):
            if valor != valor.strip() or "  " in valor or not any(c.isalnum() for c in valor):
                errores.append(f"{etiquetas[campo]} requiere texto y solo admite un espacio entre palabras.")
        elif " " in valor:
            if campo == "username":
                errores.append("El nombre de usuario va sin espacios. Prueba con andres_felipe.")
            elif campo not in ("first_name", "last_name"):
                errores.append(f"{etiquetas[campo]} no permite espacios.")
    for campo in ("first_name", "last_name"):
        partes = re.split("[-'’]", datos[campo])
        if not all(parte.isalpha() for parte in partes):
            if not nombre_valido(datos[campo]):
                errores.append(f"{etiquetas[campo]} admite letras y un solo espacio entre palabras. "
                               "Evita números y espacios al inicio o al final.")
    if any(c.isspace() or unicodedata.category(c).startswith("C") for c in password + password2):
        errores.append("La contraseña no admite espacios ni caracteres invisibles.")
    if errores:
        return errores

    if not datos["username"]:
        errores.append("El nombre de usuario es obligatorio.")
    elif len(datos["username"]) > 150:
        errores.append("El nombre de usuario no puede superar los 150 caracteres.")
    # si solo cambian las mayusculas sigue siendo el mismo usuario
    elif User.objects.filter(username__iexact=datos["username"]).exists():
        errores.append("Ese nombre de usuario ya está en uso.")

    try:
        UnicodeUsernameValidator()(datos["username"])
    except ValidationError:
        errores.append("El nombre de usuario contiene caracteres no permitidos.")
    if not datos["last_name"]:
        errores.append("El apellido es obligatorio.")
    if not datos["first_name"]:
        errores.append("El nombre es obligatorio.")

    correo = datos["email"]
    if correo.casefold() != datos["email2"].casefold():
        errores.append("Los correos electrónicos no coinciden.")
    if len(correo) > 254:
        errores.append("El correo electrónico es demasiado largo.")
    try:
        validate_email(correo)
    except ValidationError:
        errores.append("El correo electrónico no es válido.")
    else:
        if User.objects.filter(email__iexact=correo).exists():
            errores.append("Ya existe una cuenta con ese correo electrónico.")

    for campo, etiqueta, limite in (
        ("first_name", "El nombre", 150),
        ("last_name", "El apellido", 150),
        ("telefono", "El teléfono", 15),
        ("direccion", "La dirección", 200),
        ("barrio", "El barrio", 80),
    ):
        if len(datos[campo]) > limite:
            errores.append(f"{etiqueta} no puede superar {limite} caracteres.")

    if not (datos["telefono"].isascii() and datos["telefono"].isdecimal() and 7 <= len(datos["telefono"]) <= 15):
        errores.append("El teléfono es obligatorio y debe contener entre 7 y 15 números.")

    if not password.strip() or not 12 <= len(password) <= 256 or "\n" in password or "\r" in password:
        errores.append("La contraseña debe tener entre 12 y 256 caracteres.")
    # pedimos la clave dos veces por si se escribio mal
    if password != password2:
        errores.append("Las contraseñas no coinciden.")
    elif 12 <= len(password) <= 256:
        try:
            validate_password(password, user=User(username=datos["username"], email=correo, first_name=datos["first_name"], last_name=datos["last_name"]))
        except ValidationError as error:
            errores.extend(error.messages)

    return errores


@sensitive_post_parameters()
def registro(request):
    if request.user.is_authenticated:
        return redirect("inicio")

    errores = []
    datos = {}

    if request.method == "POST":
        datos = {campo: unicodedata.normalize("NFC", request.POST.get(campo, "")) for campo in CAMPOS_REGISTRO}
        datos["username"] = User.normalize_username(datos["username"])
        password = request.POST.get("password", "")
        password2 = request.POST.get("password2", "")
        if not permitir("registro-ip", request.META.get("REMOTE_ADDR", ""), 20):
            errores = ["Demasiados intentos. Intente nuevamente más tarde."]
        else:
            errores = validar_registro(datos, password, password2)
        if not errores:
            alta = {**datos, "email": datos["email"].lower(), "hash": make_password(password)}
            # el segundo correo solo sirve para confirmar que ambos coincidan
            alta.pop("email2")
            if settings.VERIFICAR_CORREO:
                if iniciar_verificacion(request, alta):
                    return redirect("verificar_correo")
                errores.append("No se pudo enviar el código. No se creó la cuenta. Intente más tarde.")
            else:
                try:
                    usuario = crear_cliente(alta)
                except IntegrityError:
                    errores.append("Verifique el usuario y el correo.")
                else:
                    login(request, usuario)
                    return redirect("inicio")

    return render(request, "app_usuarios/registro.html", {"errores": errores, "datos": datos})


def ingreso_usuario(request):
    if request.user.is_authenticated:
        return redirect("inicio")

    siguiente = request.POST.get("next") or request.GET.get("next", "")
    error = None

    if request.method == "POST":
        usuario = authenticate(
            request,
            username=request.POST.get("username", ""),
            password=request.POST.get("password", ""),
        )
        if usuario is not None:
            login(request, usuario)
            messages.success(request, f"Hola de nuevo, {usuario.first_name or usuario.username}.")
            destino_seguro = url_has_allowed_host_and_scheme(
                siguiente, allowed_hosts={request.get_host()}, require_https=request.is_secure()
            )
            if siguiente.startswith("/") and not siguiente.startswith("//") and destino_seguro:
                return redirect(siguiente)
            return redirect("inicio")
        error = "Usuario o contraseña incorrectos."

    return render(request, "app_usuarios/ingreso_usuario.html", {"error": error, "siguiente": siguiente})


@sensitive_post_parameters()
def iniciar_sesion(request):
    if not settings.VERIFICAR_CORREO:
        return ingreso_usuario(request)
    if request.user.is_authenticated:
        return redirect("inicio")
    siguiente = request.POST.get("next") or request.GET.get("next", "")
    error = None
    if request.method == "POST":
        correo = request.POST.get("email", "").lower()
        password = request.POST.get("password", "")
        ip = request.META.get("REMOTE_ADDR", "")
        if not permitir("login-ip", ip, 120) or not permitir("login-correo", correo[:254], 10):
            error = "Demasiados intentos. Intente nuevamente en 15 minutos."
        elif not password or len(password) > 256 or any(ord(c) < 32 or ord(c) == 127 for c in correo):
            error = "Correo o contraseña incorrectos."
        else:
            candidatos = list(User.objects.filter(email__iexact=correo)[:2]) if correo and len(correo) <= 254 else []
            username = candidatos[0].username if len(candidatos) == 1 else None
            # Una contraseña se verifica también cuando no existe la cuenta, para reducir diferencias de tiempo.
            if username is None:
                User().set_password(password)
                usuario = None
            else:
                usuario = authenticate(request, username=username, password=password) if password else None
            if usuario is not None:
                request.session.pop("verificacion", None)
                login(request, usuario)
                if siguiente.startswith("/") and not siguiente.startswith("//") and url_has_allowed_host_and_scheme(
                    siguiente, {request.get_host()}, require_https=request.is_secure()
                ):
                    return redirect(siguiente)
                return redirect("inicio")
            else:
                error = "Correo o contraseña incorrectos."
    return render(request, "app_usuarios/login.html", {"error": error, "siguiente": siguiente})


@require_http_methods(["GET", "POST"])
@sensitive_post_parameters()
def confirmar_alta(request):
    if not settings.VERIFICAR_CORREO:
        return redirect("login")
    if request.method == "POST":
        token = request.POST.get("token", "")
        try:
            confirmado = len(token) == 129 and confirmar_enlace(token)
        except IntegrityError:
            confirmado = False
        if confirmado:
            if request.session.get("verificacion", {}).get("id") == token[:64]:
                request.session.pop("verificacion", None)
            messages.success(request, "Cuenta confirmada. Inicie sesión con su correo y contraseña.")
            return redirect("login")
        return render(request, "app_usuarios/confirmar_alta.html", {"invalido": True}, status=400)
    return render(request, "app_usuarios/confirmar_alta.html")


@sensitive_post_parameters()
def verificar_correo(request):
    # el codigo debe corresponder al registro que se inicio en esta sesion
    if not settings.VERIFICAR_CORREO:
        return redirect("login")
    pendiente = request.session.get("verificacion")
    if request.user.is_authenticated:
        return redirect("inicio")
    if not pendiente or pendiente.get("usuario") is not None:
        request.session.pop("verificacion", None)
        return redirect("registro")
    error = None
    if request.method == "POST":
        codigo = request.POST.get("codigo", "")
        if not re.fullmatch("[0-9]{6}", codigo):
            codigo = ""
        try:
            usuario, error = comprobar_verificacion(request, codigo)
        except IntegrityError:
            request.session.pop("verificacion", None)
            messages.error(request, "No se completó el registro. Revise el usuario y el correo.")
            return redirect("registro")
        if usuario is not None:
            messages.success(request, "Cuenta confirmada. Inicie sesión con su correo y contraseña.")
            return redirect("login")
    return render(request, "app_usuarios/verificar.html", {"error": error, "alta": True})


@require_POST
def cerrar_sesion(request):
    # aca terminamos la sesion para que nadie mas entre con esa cuenta
    logout(request)
    messages.info(request, "Su sesión se cerró correctamente.")
    return redirect("inicio")

@login_required
def perfil(request):
    perfil_cliente, _ = Perfil.objects.get_or_create(usuario=request.user)
    mascotas = Mascota.objects.filter(propietario=request.user)
    return render(request, "app_usuarios/perfil.html", {"perfil": perfil_cliente, "mascotas": mascotas})


@login_required
def nueva_mascota(request):
    errores = []
    datos = {}

    if request.method == "POST":
        datos = {campo: request.POST.get(campo, "").strip() for campo in ("nombre", "especie", "raza", "edad_anios")}
        especies_validas = [codigo for codigo, _ in Mascota.ESPECIES]

        if any(any(ord(c) < 32 or ord(c) == 127 for c in valor) for valor in datos.values()):
            errores.append("Los campos no admiten caracteres de control.")
        if not datos["nombre"]:
            errores.append("El nombre de la mascota es obligatorio.")
        if datos["especie"] not in especies_validas:
            errores.append("Seleccione una especie válida.")
        if len(datos["nombre"]) > 60 or len(datos["raza"]) > 60:
            errores.append("El nombre y la raza pueden tener hasta 60 caracteres cada uno.")
        edad = datos["edad_anios"]
        if not edad.isascii() or not edad.isdecimal() or len(edad) > 2 or int(edad) > 40:
            errores.append("La edad debe ser un número entero entre 0 y 40.")

        if not errores:
            Mascota.objects.create(
                propietario=request.user,
                nombre=datos["nombre"],
                especie=datos["especie"],
                raza=datos["raza"],
                edad_anios=int(datos["edad_anios"]),
            )
            messages.success(request, f"{datos['nombre']} fue registrado(a) correctamente.")
            return redirect("perfil")

    return render(
        request,
        "app_usuarios/mascota_form.html",
        {"errores": errores, "datos": datos, "especies": Mascota.ESPECIES},
    )
