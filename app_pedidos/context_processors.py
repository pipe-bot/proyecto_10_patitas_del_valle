from .carrito import cantidad_total


def datos_carrito(request):
    """Hace que 'carrito_cantidad' esté disponible en TODAS las plantillas."""
    return {"carrito_cantidad": cantidad_total(request)}
