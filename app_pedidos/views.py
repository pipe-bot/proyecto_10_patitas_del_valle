from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import F
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from app_catalogo.models import Producto
from app_usuarios.models import Perfil
from app_usuarios.permisos import es_administrador

from . import carrito
from .models import DetallePedido, Pedido


def ver_carrito(request):
    items, total = carrito.detallar(request)
    if len(items) != len(carrito.leer(request)):
        carrito.guardar(request, {str(item["producto"].pk): item["cantidad"] for item in items})
        messages.warning(request, "Se retiraron los productos agotados o no disponibles.")
    return render(request, "app_pedidos/carrito.html", {"items": items, "total": total})


@require_POST
def agregar_al_carrito(request, id):
    producto = get_object_or_404(Producto, id=id, disponible=True)
    cantidad = carrito.cantidad_valida(request.POST)
    if cantidad is None or producto.precio <= 0:
        messages.error(request, "Revise el producto e ingrese una cantidad entera entre 1 y 1000.")
        return redirect("detalle_producto", id=id)
    ya_en_carrito = carrito.cantidad_de(request, producto.id)

    if ya_en_carrito + cantidad > 1000:
        messages.error(request, "El máximo por producto es de 1000 unidades.")
        return redirect("detalle_producto", id=id)
    if ya_en_carrito + cantidad > producto.stock:
        disponibles = max(0, producto.stock - ya_en_carrito)
        messages.error(
            request,
            f"No hay suficiente inventario de «{producto.nombre}». Puede agregar hasta {disponibles} unidad(es) más.",
        )
        return redirect("detalle_producto", id=producto.id)

    carrito.agregar(request, producto.id, cantidad)
    messages.success(request, f"«{producto.nombre}» se agregó al carrito.")
    return redirect("ver_carrito")


@require_POST
def actualizar_carrito(request, id):
    if not carrito.cantidad_de(request, id):
        messages.error(request, "El producto no está en el carrito.")
        return redirect("ver_carrito")
    producto = Producto.objects.filter(pk=id, disponible=True, precio__gt=0, stock__gt=0).first()
    if producto is None:
        carrito.quitar(request, id)
        messages.warning(request, "El producto ya no está disponible.")
        return redirect("ver_carrito")
    cantidad = carrito.cantidad_valida(request.POST)
    if cantidad is None:
        messages.error(request, "Ingrese una cantidad entera entre 1 y 1000. Para eliminar use Quitar.")
        return redirect("ver_carrito")

    if cantidad > producto.stock:
        messages.error(request, f"Solo hay {producto.stock} unidad(es) de «{producto.nombre}».")
    else:
        carrito.fijar(request, producto.id, cantidad)
        messages.info(request, "Carrito actualizado.")
    return redirect("ver_carrito")


@require_POST
def quitar_del_carrito(request, id):
    carrito.quitar(request, id)
    messages.info(request, "Producto retirado del carrito.")
    return redirect("ver_carrito")


@require_POST
def vaciar_carrito(request):
    carrito.vaciar(request)
    messages.info(request, "Su carrito quedó vacío.")
    return redirect("ver_carrito")


class InventarioInsuficiente(Exception):
    pass


@transaction.atomic
def guardar_pedido(cliente, datos, items):
    # El descuento solo se aplica si aún hay stock al momento de escribir.
    if not items:
        raise InventarioInsuficiente("El carrito está vacío.")
    detalles = []
    for item in sorted(items, key=lambda item: item["producto"].pk):
        producto = item["producto"]
        cantidad = item["cantidad"]
        if type(cantidad) is not int or not 1 <= cantidad <= 1000 or producto.precio <= 0:
            raise InventarioInsuficiente("Cantidad o precio inválido.")
        # antes de descontar revisamos que siga el mismo precio y alcance el inventario
        actualizado = Producto.objects.filter(
            pk=producto.pk, disponible=True, stock__gte=cantidad, precio=producto.precio
        ).update(stock=F("stock") - cantidad)
        if not actualizado:
            raise InventarioInsuficiente(
                f"El precio o el inventario de «{producto.nombre}» cambió. Revise el carrito."
            )
        producto.refresh_from_db(fields=["nombre", "precio"])
        detalles.append(DetallePedido(
            producto=producto,
            nombre_producto=producto.nombre,
            precio_unitario=producto.precio,
            cantidad=cantidad,
        ))

    total = sum(detalle.subtotal for detalle in detalles)
    if total >= 10**10:
        raise InventarioInsuficiente("El total excede el límite. Divida su pedido.")
    pedido = Pedido.objects.create(cliente=cliente, total=total, **datos)
    for detalle in detalles:
        detalle.pedido = pedido
    # guardamos todos los productos del pedido de una sola vez
    DetallePedido.objects.bulk_create(detalles)
    return pedido


@login_required
def confirmar_pedido(request):
    # aca revisamos el carrito antes de pasar el pedido
    items, total = carrito.detallar(request)
    if len(items) != len(carrito.leer(request)):
        messages.warning(request, "Revise su carrito: hay productos agotados o no disponibles.")
        return redirect("ver_carrito")
    if not items:
        messages.warning(request, "Su carrito está vacío. Agregue productos antes de confirmar.")
        return redirect("lista_productos")

    perfil = Perfil.objects.filter(usuario=request.user).first()
    datos = {
        "direccion_entrega": perfil.direccion if perfil else "",
        "metodo_pago": "CONTRAENTREGA",
        "notas": "",
    }
    errores = []

    if request.method == "POST":
        datos = {
            "direccion_entrega": request.POST.get("direccion_entrega", "").strip(),
            "metodo_pago": request.POST.get("metodo_pago", ""),
            "notas": request.POST.get("notas", "").strip(),
        }
        if any(any(ord(c) < 32 or ord(c) == 127 for c in valor) for valor in datos.values()):
            errores.append("Los campos contienen caracteres no permitidos.")
        metodos_validos = [codigo for codigo, _ in Pedido.METODOS_PAGO]

        if not datos["direccion_entrega"]:
            errores.append("La dirección de entrega es obligatoria.")
        elif len(datos["direccion_entrega"]) > 200:
            errores.append("La dirección de entrega no puede superar 200 caracteres.")
        if len(datos["notas"]) > 200:
            errores.append("Las notas no pueden superar 200 caracteres.")
        if datos["metodo_pago"] not in metodos_validos:
            errores.append("Seleccione un método de pago válido.")
        for item in items:
            producto = item["producto"]
            if not producto.disponible:
                errores.append(f"«{producto.nombre}» ya no está disponible.")
            elif item["cantidad"] > producto.stock:
                errores.append(f"Solo quedan {producto.stock} unidad(es) de «{producto.nombre}».")

        if not errores:
            try:
                pedido = guardar_pedido(request.user, datos, items)
            except InventarioInsuficiente as error:
                errores.append(str(error))
            else:
                carrito.vaciar(request)
                messages.success(request, f"¡Gracias por su compra! Su pedido #{pedido.id} fue registrado.")
                return redirect("detalle_pedido", id=pedido.id)

    contexto = {
        "items": items,
        "total": total,
        "datos": datos,
        "errores": errores,
        "metodos_pago": Pedido.METODOS_PAGO,
    }
    return render(request, "app_pedidos/confirmar.html", contexto)


@login_required
def mis_pedidos(request):
    pedidos = Pedido.objects.filter(cliente=request.user)
    return render(request, "app_pedidos/mis_pedidos.html", {"pedidos": pedidos})


@login_required
def detalle_pedido(request, id):
    if es_administrador(request.user) and request.user.has_perm("app_pedidos.view_pedido"):
        pedido = get_object_or_404(Pedido, id=id)
    else:
        pedido = get_object_or_404(Pedido, id=id, cliente=request.user)
    return render(request, "app_pedidos/pedido_detalle.html", {"pedido": pedido})
