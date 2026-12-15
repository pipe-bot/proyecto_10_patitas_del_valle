from decimal import Decimal
from django.core.validators import MinValueValidator
from django.conf import settings
from django.db import models

from app_catalogo.models import Producto


class Pedido(models.Model):
    ESTADOS = [
        ("PENDIENTE", "Pendiente"),
        ("PAGADO", "Pagado"),
        ("ENVIADO", "Enviado"),
        ("ENTREGADO", "Entregado"),
        ("CANCELADO", "Cancelado")
    ]
    METODOS_PAGO = [
        ("CONTRAENTREGA", "Pago contra entrega"),
        ("TRANSFERENCIA", "Transferencia bancaria"),
    ]

    cliente = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="pedidos")
    creado_en = models.DateTimeField(auto_now_add=True)
    estado = models.CharField(max_length=10, choices=ESTADOS, default="PENDIENTE")
    metodo_pago = models.CharField(max_length=15, choices=METODOS_PAGO, default="CONTRAENTREGA")
    direccion_entrega = models.CharField(max_length=200)
    notas = models.CharField(max_length=200, blank=True)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(Decimal("0"))])

    class Meta:
        ordering = ["-creado_en"]
        constraints = [models.CheckConstraint(condition=models.Q(total__gte=0), name="pedido_total_no_negativo")]

    def __str__(self):
        return f"Pedido #{self.id} de {self.cliente.username}"


class DetallePedido(models.Model):
    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name="detalles")
    # si el producto ya aparece en un pedido no se puede borrar
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT)
    nombre_producto = models.CharField(max_length=120)
    precio_unitario = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    cantidad = models.PositiveIntegerField(validators=[MinValueValidator(1)])

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(cantidad__gte=1), name="detalle_cantidad_positiva"),
                       models.CheckConstraint(condition=models.Q(precio_unitario__gt=0), name="detalle_precio_positivo")]

    @property
    def subtotal(self):
        return self.precio_unitario * self.cantidad

    def __str__(self):
        return f"{self.cantidad} x {self.nombre_producto}"
