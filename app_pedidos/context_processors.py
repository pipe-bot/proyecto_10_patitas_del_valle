from .carrito import cantidad_total


def datos_carrito(request):
    # asi se ve la cantidad del carrito en cualquier pagina
    return {"carrito_cantidad": cantidad_total(request)}
