"""Funciones para manejar el carrito de compras guardado en la sesión del usuario.

El carrito es un diccionario {id_del_producto: cantidad}. Las claves se guardan
como texto porque la sesión se almacena en formato JSON.
"""
from decimal import Decimal

from app_catalogo.models import Producto

CLAVE_SESION = "carrito"


def leer(request):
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
    """Deja el producto con exactamente 'cantidad' unidades (0 lo elimina)."""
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
    """Devuelve (items, total) consultando los productos reales en la base de datos."""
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
    if len(valores) != 1:
        return None
    valor = valores[0]
    if not (0 < len(valor) <= 10 and valor.isascii() and valor.isdecimal()):
        return None
    cantidad = int(valor)
    return cantidad if 1 <= cantidad <= 1000 else None
