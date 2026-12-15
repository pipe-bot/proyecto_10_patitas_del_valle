# el id del producto queda como texto porque la sesion usa json
from decimal import Decimal

from app_catalogo.models import Producto

CLAVE_SESION = "carrito"


def leer(request):
    # cada cliente tiene su carrito en la sesion
    datos = request.session.get(CLAVE_SESION, {})
    if not isinstance(datos, dict):
        guardar(request, {})
        return {}
    validos = {
        clave: cantidad for clave, cantidad in datos.items()
        if isinstance(clave, str) and 0 < len(clave) <= 19
        and clave.isascii() and clave.isdecimal() and not clave.startswith("0")
        and int(clave) <= 2**63 - 1 and type(cantidad) is int and 0 < cantidad <= 1000
    }
    if len(validos) != len(datos):
        guardar(request, validos)
    return validos


def guardar(request, carrito):
    # guardamos los cambios para que el carrito siga ahi al cambiar de pagina
    request.session[CLAVE_SESION] = carrito
    request.session.modified = True


def cantidad_de(request, producto_id):
    return leer(request).get(str(producto_id), 0)


def agregar(request, producto_id, cantidad=1):
    carrito = leer(request)
    clave = str(producto_id)
    carrito[clave] = carrito.get(clave, 0) + cantidad
    guardar(request, carrito)


def fijar(request, producto_id, cantidad):
    # si la cantidad queda en cero sacamos el producto del carrito
    carrito = leer(request)
    clave = str(producto_id)
    if cantidad <= 0:
        carrito.pop(clave, None)
    else:
        carrito[clave] = cantidad
    guardar(request, carrito)


def quitar(request, producto_id):
    fijar(request, producto_id, 0)


def vaciar(request):
    guardar(request, {})


def cantidad_total(request):
    return sum(leer(request).values())


def detallar(request):
    # aca cruzamos lo que hay en el carrito con los productos de la tienda
    # para calcular el total usamos los precios actuales de la tienda
    carrito = leer(request)
    ids = [int(clave) for clave in carrito]
    productos = Producto.objects.filter(id__in=ids, disponible=True, stock__gt=0, precio__gt=0)

    items = []
    total = Decimal("0")
    for producto in productos:
        cantidad = carrito[str(producto.id)]
        subtotal = producto.precio * cantidad
        items.append({"producto": producto, "cantidad": cantidad, "subtotal": subtotal})
        total += subtotal
    return items, total


def cantidad_valida(datos):
    valores = datos.getlist("cantidad")
    # si mandan dos cantidades para el mismo producto no escogemos una al azar
    if len(valores) != 1:
        return None
    valor = valores[0]
    if not (0 < len(valor) <= 10 and valor.isascii() and valor.isdecimal()):
        return None
    cantidad = int(valor)
    return cantidad if 1 <= cantidad <= 1000 else None
