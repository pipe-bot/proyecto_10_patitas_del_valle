from django.urls import path

from . import views
from django.contrib.auth import views as auth_views
from .recuperacion import RecuperarClave
from django.urls import reverse_lazy

urlpatterns = [
    path('confirmar-cuenta/', views.confirmar_alta, name='confirmar_alta'),
    path('recuperar/', RecuperarClave.as_view(success_url=reverse_lazy('password_reset_done')), name='password_reset'),
    path('recuperar/enviado/', auth_views.PasswordResetDoneView.as_view(template_name='app_usuarios/recuperar_enviado.html'), name='password_reset_done'),
    path('recuperar/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(template_name='app_usuarios/recuperar_confirmar.html', success_url=reverse_lazy('password_reset_complete')), name='password_reset_confirm'),
    path('recuperar/listo/', auth_views.PasswordResetCompleteView.as_view(template_name='app_usuarios/recuperar_listo.html'), name='password_reset_complete'),
    path('registro/', views.registro, name='registro'),
    path('login/', views.iniciar_sesion, name='login'),
    path('verificar/', views.verificar_correo, name='verificar_correo'),
    path('logout/', views.cerrar_sesion, name='logout'),
    path('perfil/', views.perfil, name='perfil'),
    path('mascotas/nueva/', views.nueva_mascota, name='nueva_mascota'),
]
