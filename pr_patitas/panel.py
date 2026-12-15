from django.contrib.admin import AdminSite
from django.contrib.admin.forms import AdminAuthenticationForm
from django.core.exceptions import ValidationError


class AccesoPanel(AdminAuthenticationForm):
    def confirm_login_allowed(self, user):
        from app_usuarios.permisos import es_administrador
        # primero dejamos que django revise el acceso y luego miramos el rol
        super().confirm_login_allowed(user)
        if not es_administrador(user):
            raise ValidationError("No se pudo iniciar sesión en el panel.")


class Panel(AdminSite):
    login_form = AccesoPanel

    def has_permission(self, request):
        from app_usuarios.permisos import es_administrador
        return es_administrador(request.user)
