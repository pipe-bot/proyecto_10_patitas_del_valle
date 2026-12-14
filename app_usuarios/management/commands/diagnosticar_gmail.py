"""Comprueba la conexión de Python sin leer credenciales ni enviar mensajes."""
import socket
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, getproxies, proxy_bypass

from django.core.management.base import BaseCommand

from pr_patitas.gmail_backend import SinRedireccion


class Command(BaseCommand):
    help = "Comprueba DNS, proxy y HTTPS de Gmail y OAuth sin enviar correos."

    def resolver(self, host, etiqueta):
        try:
            socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        except OSError as exc:
            self.stdout.write(f"  DNS {etiqueta}: {type(exc).__name__} ({exc.errno})")
        else:
            self.stdout.write(f"  DNS {etiqueta}: OK")

    def handle(self, *args, **options):
        for host in ("oauth2.googleapis.com", "gmail.googleapis.com"):
            self.stdout.write(host)
            self.resolver(host, "directo")
            proxy = getproxies().get("https")
            if proxy and not proxy_bypass(host):
                self.stdout.write("  Proxy HTTPS activo")
                try:
                    nombre = urlsplit(proxy if "://" in proxy else "//" + proxy).hostname
                except ValueError:
                    nombre = None
                if nombre:
                    self.resolver(nombre, "del proxy")
                else:
                    self.stdout.write("  Dirección del proxy inválida")
            else:
                self.stdout.write("  Sin proxy HTTPS activo")
            solicitud = Request(f"https://{host}/", method="HEAD")
            try:
                with build_opener(SinRedireccion()).open(solicitud, timeout=10) as respuesta:
                    estado = respuesta.status
            except HTTPError as exc:
                # Una respuesta 404 o 405 también confirma que hubo respuesta HTTP.
                estado = exc.code
                exc.close()
            except (OSError, ValueError) as exc:
                causa = exc.reason if isinstance(exc, URLError) else exc
                self.stdout.write(f"  HTTPS: {type(causa).__name__} ({getattr(causa, 'errno', None)})")
                continue
            self.stdout.write(f"  HTTPS: respuesta HTTP {estado}")
