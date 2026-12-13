from app_usuarios.test_helpers import sesion_verificada
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse


class SesionTest(TestCase):
    def test_cierre_cliente(self):
        sesion_verificada(self.client, User.objects.create_user("cliente", "cliente@example.com"))
        self.assertRedirects(self.client.get(reverse("admin:index")),
                             "/admin/login/?next=/admin/", fetch_redirect_response=False)
        self.assertRedirects(self.client.get(reverse("inicializar")), reverse("inicio"),
                             fetch_redirect_response=False)
        perfil = self.client.get(reverse("perfil"))
        self.assertContains(perfil, "pageshow")
        self.assertIn("no-store", perfil["Cache-Control"])
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        self.assertEqual(self.client.post(reverse("logout")).status_code, 302)
        for nombre in ("perfil", "mis_citas", "mis_pedidos", "inicializar"):
            respuesta = self.client.get(reverse(nombre))
            self.assertRedirects(respuesta, reverse("login") + "?next=" + reverse(nombre),
                                 fetch_redirect_response=False)
            self.assertIn("no-store", respuesta["Cache-Control"])

    def test_cierre_admin(self):
        sesion_verificada(self.client, User.objects.create_superuser("admin", "admin@example.com"))
        panel = self.client.get(reverse("admin:index"))
        self.assertContains(panel, "pagehide")
        self.assertIn("no-store", panel["Cache-Control"])
        self.client.post(reverse("admin:logout"))
        self.assertRedirects(self.client.get(reverse("admin:index")),
                             "/admin/login/?next=/admin/", fetch_redirect_response=False)
