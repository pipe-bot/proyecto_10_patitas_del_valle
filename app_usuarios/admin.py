from django.contrib import admin

from .models import Mascota, Perfil


class PerfilAdmin(admin.ModelAdmin):
    def get_readonly_fields(self, request, obj=None):
        return ("usuario",) if obj else ()

    list_display = ("usuario", "telefono", "barrio")
    search_fields = ("usuario__username", "telefono", "barrio")


class MascotaAdmin(admin.ModelAdmin):
    def get_readonly_fields(self, request, obj=None):
        return ("propietario",) if obj else ()

    list_display = ("nombre", "especie", "raza", "edad_anios", "propietario")
    list_filter = ("especie",)
    search_fields = ("nombre", "propietario__username")


admin.site.register(Perfil, PerfilAdmin)
admin.site.register(Mascota, MascotaAdmin)

from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserChangeForm, AdminUserCreationForm
from django import forms


class CorreoObligatorio:
    def clean_username(self):
        usuario = self.cleaned_data['username']
        if User.objects.filter(username__iexact=usuario).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('Este nombre de usuario ya está registrado.')
        return usuario

    def clean_email(self):
        correo = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=correo).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('Este correo ya está registrado.')
        return correo


class UsuarioCambioForm(CorreoObligatorio, UserChangeForm):
    email = forms.EmailField(required=True, max_length=254)


class UsuarioAltaForm(CorreoObligatorio, AdminUserCreationForm):
    email = forms.EmailField(required=True, max_length=254)

    class Meta(AdminUserCreationForm.Meta):
        fields = ('username', 'email')


class UsuarioAdmin(UserAdmin):
    # Solo un superusuario puede cambiar credenciales, roles o permisos.
    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser and super().has_change_permission(request, obj)

    def has_add_permission(self, request):
        return request.user.is_superuser and super().has_add_permission(request)

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser and super().has_delete_permission(request, obj)

    form = UsuarioCambioForm
    add_form = UsuarioAltaForm
    add_fieldsets = ((None, {'classes': ('wide',), 'fields': ('username', 'email', 'usable_password', 'password1', 'password2')}),)


admin.site.unregister(User)
admin.site.register(User, UsuarioAdmin)
