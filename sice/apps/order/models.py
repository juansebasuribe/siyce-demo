from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.client.models import Client
from apps.base.models import OrderBase
from apps.base.models import OrderItemBase
from apps.base.models import OrderHistoryBase
from apps.order.types import OrderPayment
from apps.order.types import OrderStatus

User = get_user_model()

class Order(OrderBase):
    """Modelo concreto para órdenes"""
    
    client = models.ForeignKey(
        Client,
        null=True, blank=True,
        on_delete=models.PROTECT,
        related_name='orders',
        verbose_name=_("Cliente"),
        help_text=_("Cliente asociado a esta orden")
    )
    
    payment_type = models.CharField(
        max_length=10,
        choices=OrderPayment.choices,
        default='cash',
        verbose_name=_("Tipo de pago")
    )
    
    is_paid = models.BooleanField(
        default=False,
        verbose_name=_("Pagada"),
        help_text=_("Indica si la orden ha sido pagada (aplica para crédito)")
    )
    paid_date = models.DateTimeField(
        null=True, blank=True,
        verbose_name=_("Fecha de pago")
    )
    due_date = models.DateField(
        null=True, blank=True,
        default=timezone.now(),
        verbose_name=_("Fecha de vencimiento"),
        help_text=_("Fecha límite de pago para créditos")
    )
    
    status = models.CharField(
        max_length=20,
        choices=OrderStatus.choices,
        default=OrderStatus.PENDING
    )
    
    cart = models.OneToOneField(
        'cart.Cart',
        on_delete=models.PROTECT,
        related_name='order',
        verbose_name=_("Carrito"),
        help_text=_("Carrito del cual se creó esta orden")
    )

    # Vendedor que crea la orden (se obtiene del carrito)
    seller = models.ForeignKey(
        'user.CustomUser',
        on_delete=models.PROTECT,
        related_name='orders_created',
        verbose_name=_("Vendedor"),
        help_text=_("Vendedor que creó la orden")
    )

    # Location (bodega) asociada al vendedor
    location = models.ForeignKey(
        'warehouse.Location',
        on_delete=models.PROTECT,
        related_name='orders',
        verbose_name=_("Ubicación/Bodega"),
        help_text=_("Ubicación/Bodega desde donde se despachará la orden")
    )
    
    order_date = models.DateTimeField(
        auto_now_add=True,
        verbose_name=_("Fecha de orden"),
        help_text=_("Fecha y hora en que se creó la orden")
    )

    processed_date = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name=_("Fecha de procesamiento"),
        help_text=_("Fecha y hora en que se procesó la orden")
    )

    shipped_date = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name=_("Fecha de envío"),
        help_text=_("Fecha y hora en que se envió la orden")
    )

    delivered_date = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name=_("Fecha de entrega"),
        help_text=_("Fecha y hora en que se entregó la orden")
    )

    # Campo para tracking
    tracking_number = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name=_("Número de seguimiento"),
        help_text=_("Número de seguimiento para el envío")
    )
    
    shipping_address = models.TextField(
        verbose_name=_("Dirección de envío"),
        help_text=_("Dirección completa de envío")
    )

    
    class Meta:
        verbose_name = _("Orden")
        verbose_name_plural = _("Órdenes")
        db_table = 'order_orders'
        indexes = [
            models.Index(fields=['order_uuid']),  # Nuevo índice
            models.Index(fields=['status']),
            models.Index(fields=['seller']),
            models.Index(fields=['location']),
            models.Index(fields=['order_date']),
            models.Index(fields=['cart']),
        ]
        ordering = ['-creation_date']

    def __str__(self):
        return f"Orden {self.order_uuid} - {self.get_status_display()} - {self.seller.username}"

    @property
    def uuid_order(self):
        """Retorna el UUID de la orden como string"""
        return str(self.order_uuid)

    def clean(self):
        """Validaciones de la orden"""
        super().clean()
        
        if self.total_items < 0:
            raise ValidationError(_("El total de items no puede ser negativo"))
        
        if self.total_price < 0:
            raise ValidationError(_("El precio total no puede ser negativo"))

        # Validar que el carrito tenga items
        if self.cart and self.cart.total_items == 0:
            raise ValidationError(_("No se puede crear una orden con un carrito vacío"))

    def save(self, *args, **kwargs):
        """Sobrescribir save para establecer seller y location automáticamente"""
        # Solo establecer seller desde el carrito si es nuevo
        if not self.pk and self.cart:
            self.seller = self.cart.user
    
        super().save(*args, **kwargs)

    def update_totals(self):
        """
        Implementación concreta de update_totals
        Actualiza los totales de la orden basado en los items
        """
        from decimal import Decimal

        # Calcular usando Python para evitar problemas de tipos
        total_items = 0
        total_price = Decimal('0.00')
        
        for item in self.items.all():
            total_items += item.quantity
            total_price += item.get_total_price()
        
        self.total_items = total_items
        self.total_price = total_price
        self.save(update_fields=['total_items', 'total_price', 'update_date'])

    def can_be_processed(self):
        """Verifica si la orden puede ser procesada"""
        return self.status == OrderStatus.NOT_PROCESSED

    def can_be_cancelled(self):
        """Verifica si la orden puede ser cancelada"""
        return self.status in [OrderStatus.NOT_PROCESSED, OrderStatus.PROCESSED]

    def process_order(self):
        """Procesa la orden y actualiza el inventario de la location asociada"""
        if not self.can_be_processed():
            raise ValidationError(_("La orden no puede ser procesada en su estado actual"))

        # Aquí irá la lógica para actualizar el inventario de la location específica
        self._update_inventory()
        
        self.status = OrderStatus.PROCESSED
        self.processed_date = timezone.now()
        self.save()

    def cancel_order(self):
        """Cancela la orden"""
        if not self.can_be_cancelled():
            raise ValidationError(_("La orden no puede ser cancelada en su estado actual"))

        self.status = OrderStatus.CANCELLED
        self.save()

    def _update_inventory(self):
        """
        Actualiza el inventario de la location asociada al vendedor.
        Este método será implementado completamente cuando tengamos la lógica de inventario.
        """
        # Placeholder para la lógica de actualización de inventario
        # Se restarán las cantidades de los productos de la location específica
        #print(f"Actualizando inventario de la ubicación: {self.location.name}")
        #for item in self.items.all():
            #print(f"Producto: {item.product.name}, Cantidad: {item.quantity}")
            
    def get_items_count(self):
        """
        Retorna la cantidad real de items en el carrito.
        """
        return self.items.filter(active=True).count()
    
    def clear(self):
        """
        Vacía el carrito eliminando todos sus items.
        """
        self.items.all().delete()  # o hard_delete() si prefieres
        self.update_totals()


class OrderItem(OrderItemBase):
    """
    Modelo para items individuales en una orden.
    """
    
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name=_("Orden"),
        help_text=_("Orden a la que pertenece este item")
    )

    product = models.ForeignKey(
        'product.Product',
        on_delete=models.PROTECT,
        related_name='order_items',
        verbose_name=_("Producto"),
        help_text=_("Producto en la orden")
    )

    # Precio histórico (se guarda al momento de crear la orden)
    product_name = models.CharField(
        max_length=255,
        verbose_name=_("Nombre del producto"),
        help_text=_("Nombre del producto al momento de la orden")
    )

    product_bar_code = models.CharField(
        max_length=100,
        verbose_name=_("Código de barras"),
        help_text=_("Código de barras del producto al momento de la orden")
    )

    class Meta:
        verbose_name = _("Item de Orden")
        verbose_name_plural = _("Items de Orden")
        db_table = 'order_items'
        unique_together = ['order', 'product']
        indexes = [
            models.Index(fields=['order', 'product']),
        ]

    def __str__(self):
        return f"{self.quantity} x {self.product.name} - Orden {self.order.uuid_order}"

    def clean(self):
        """Validaciones del item de orden"""
        super().clean()
        
        if self.quantity <= 0:
            raise ValidationError(_("La cantidad debe ser mayor a 0"))

        # Guardar información histórica del producto
        if self.product and not self.product_name:
            self.product_name = self.product.name
            self.product_bar_code = self.product.bar_code

    def save(self, *args, **kwargs):
        """Sobrescribir save para agregar validaciones"""
        self.clean()
        
        # Establecer información histórica si no existe
        if self.product and not self.product_name:
            self.product_name = self.product.name
            self.product_bar_code = self.product.bar_code
        
        super().save(*args, **kwargs)
        
        # Actualizar totales de la orden después de guardar
        self.order.update_totals()

class OrderHistory(OrderHistoryBase):
    """Historial de cambios de estado de la orden"""
    order = models.ForeignKey(
        'Order',  # CAMBIADO de 'orders.Order'
        on_delete=models.CASCADE,
        related_name='history'
    )
    old_status = models.CharField(
        max_length=20,
        choices=OrderStatus.choices,
        blank=True,
        null=True
    )
    new_status = models.CharField(
        max_length=20,
        choices=OrderStatus.choices
    )
    
    class Meta:
        db_table = 'order_history'
        verbose_name = _("Historial de Orden")
        verbose_name_plural = _("Historiales de Orden")
        ordering = ['-creation_date']
    
    def __str__(self):
        return f"{self.order.order_uuid}: {self.old_status} → {self.new_status}"
    
