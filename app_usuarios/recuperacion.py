from django.contrib.auth.views import PasswordResetView
from django.conf import settings
from django.shortcuts import redirect
from .seguridad import permitir


class RecuperarClave(PasswordResetView):
    template_name = 'app_usuarios/recuperar.html'
    email_template_name = 'app_usuarios/recuperar_email.txt'
    subject_template_name = 'app_usuarios/recuperar_asunto.txt'

    def form_valid(self, form):
        if not settings.VERIFICAR_CORREO:
            return redirect(self.get_success_url())
        correo = form.cleaned_data['email'].strip().lower()
        ip = self.request.META.get('REMOTE_ADDR', '')
        # contamos los intentos por ip y por correo para evitar envios repetidos
        if permitir('recuperar-ip', ip, 20) and permitir('recuperar-correo', correo, 3):
            try:
                return super().form_valid(form)
            except Exception:
                # Mismo mensaje para cuentas existentes, inexistentes o con fallo de envío.
                pass
        return redirect(self.get_success_url())
