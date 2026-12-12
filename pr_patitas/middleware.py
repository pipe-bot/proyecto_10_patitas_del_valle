from django.views.decorators.cache import never_cache


def sin_cache(get_response):
    # Todas las páginas comparten un menú con información de la sesión.
    # WhiteNoise sirve los archivos estáticos antes de llegar aquí.
    return never_cache(get_response)
