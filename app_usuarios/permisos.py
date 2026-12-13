from functools import wraps

from django.contrib import messages
from django.contrib.auth.models import Group, Permission
from django.shortcuts import redirect

ROL_CLIENTE = "Cliente"
ROL_ADMINISTRADOR = "Administrador"


def crear_roles():
    """Crea (si no existen) los grupos Cliente y Administrador y devuelve ambos."""
    cliente, _ = Group.objects.get_or_create(name=ROL_CLIENTE)
    administrador, creado = Group.objects.get_or_create(name=ROL_ADMINISTRADOR)
    if not creado:
        return cliente, administrador

    # El grupo Administrador recibe todos los permisos (add, change, delete, view)
    # de los modelos del negocio. El grupo Cliente no recibe ninguno.
    permisos = Permission.objects.filter(
        content_type__app_label__in=["app_usuarios", "app_catalogo", "app_pedidos", "app_agenda"],
        content_type__model__in=["perfil", "mascota", "categoria", "producto", "servicio",
                                 "pedido", "detallepedido", "cita"],
    )
    administrador.permissions.set(permisos)
    return cliente, administrador


def es_administrador(usuario):
    """El panel exige personal activo con rol administrativo."""
    if not (usuario.is_authenticated and usuario.is_active and usuario.is_staff):
        return False
    return usuario.is_superuser or usuario.groups.filter(name=ROL_ADMINISTRADOR).exists()


def solo_administradores(vista):
    """Decorador: deja pasar solo a los administradores; a los demás los envía al inicio."""

    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if not es_administrador(request.user):
            messages.error(request, "Esta sección es solo para administradores.")
            return redirect("inicio")
        return vista(request, *args, **kwargs)

    return envoltura

def puede_inicializar(usuario):
    return es_administrador(usuario) and usuario.has_perms((
        "app_catalogo.add_categoria", "app_catalogo.add_producto", "app_catalogo.add_servicio",
    ))


def menu_admin(request):
    return {"mostrar_panel": es_administrador(request.user),
            "mostrar_carga": puede_inicializar(request.user)}
