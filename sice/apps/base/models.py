from uuid import uuid4
from django.apps import apps
from django.core.exceptions import ValidationError
from django.db.models import Sum, F
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.contrib.auth import get_user_model
from django.core.validators import MinValueValidator, MaxValueValidator
from django.core.validators import EmailValidator

from datetime import datetime

User = get_user_model()

class BaseModel(models.Model):
    """
    Clase abstracta base que proporciona campos de auditoría comunes
    a todos los modelos del sistema de inventarios.
    """
    
    # Campos de auditoría
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="%(class)s_creaciones"
    )
    
    updated_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="%(class)s_actualizaciones"
    )
    
    creation_date = models.DateTimeField(default=timezone.now, editable=False)
    update_date = models.DateTimeField(auto_now=True)
    
    # Campo para soft delete (eliminación lógica)
    active = models.BooleanField(default=True)
    
    class Meta:
        abstract = True  # Esto hace que sea una clase abstracta
    
    def delete(self, using=None, keep_parents=False):
        """Sobrescribir delete para implementar eliminación lógica"""
        self.active = False
        self.save()
    
    def hard_delete(self):
        """Eliminación física real del registro"""
        super().delete()
    
    def restore(self):
        """Restaurar un registro eliminado lógicamente"""
        self.active = True
        self.save()


class AuditModel(models.Model):
    """
    Otra clase abstracta para modelos que requieren seguimiento detallado
    de cambios (quién, cuándo y qué cambió).
    """
    
    user_modification = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="%(class)s_modificaciones"
    )
    
    modification_date = models.DateTimeField(auto_now=True)
    changes = models.JSONField(default=dict, blank=True, null=True)
    
    class Meta:
        abstract = True
    
    def record_changes(self, field, previous_value, new_value):
        """Método para registrar cambios en los campos"""
        # Inicializar changes si es None
        if self.changes is None:
            self.changes = {}
            
        if field not in self.changes:
            self.changes[field] = []
        
        self.changes[field].append({
            'date': timezone.now().isoformat(),
            'previous': previous_value,
            'new': new_value
        })
  
        
class ProductProviderRelationship(models.Model):
    """
    Tabla intermedia abstracta para la relación muchos-a-muchos entre ProductBase y Provider
    con campos adicionales específicos de la relación.
    Esta clase es abstracta para que pueda ser reutilizada por diferentes tipos de productos.
    """
    provider = models.ForeignKey(
        'provider.Provider',
        on_delete=models.CASCADE,
        verbose_name=_("Proveedor"),
        related_name="%(class)s_relationships"
    )
    
    # Campos específicos de la relación
    cost_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name=_("Precio de costo por proveedor"),
        help_text=_("Costo de adquisición del producto para este proveedor específico")
    )
    
    lead_time = models.IntegerField(
        default=0,
        verbose_name=_("Tiempo de entrega"),
        help_text=_("Tiempo de entrega en días para este proveedor")
    )
    
    minimum_order_quantity = models.IntegerField(
        default=1,
        verbose_name=_("Cantidad mínima de pedido"),
        help_text=_("Cantidad mínima que debe pedirse a este proveedor")
    )
    
    is_primary = models.BooleanField(
        default=False,
        verbose_name=_("Proveedor principal"),
        help_text=_("Indica si este es el proveedor principal para el producto")
    )
    
    class Meta:
        abstract = True
    
    def __str__(self):
        return f"{self.product.name} - {self.provider.name}"

        
class ProductBase(BaseModel, AuditModel):
    """
    Clase abstracta base para productos con campos comunes y relación con proveedores.
    """
    
    name = models.CharField(
        max_length=255,
        verbose_name=_("Nombre del producto"),
        help_text=_("Nombre descriptivo del producto")
    )
    
    description = models.TextField(
        blank=True,
        verbose_name=_("Descripción"),
        help_text=_("Descripción detallada del producto")
    )
    
    bar_code = models.CharField(
        max_length=100,
        unique=True,
        verbose_name=_("Código de barras"),
        help_text=_("Código único de identificación del producto")
    )
    
    retail_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name=_("Precio de venta"),
        help_text=_("Precio de venta del producto"),
        validators=[MinValueValidator(0)]
    )
    
    wholesale_price = models.DecimalField(
        default=0,
        max_digits=10,
        decimal_places=2,
        verbose_name=_("Precio de venta T&T"),
        help_text=_("Precio de venta del producto a T&T"),
        validators=[MinValueValidator(0)]
    )
    
    cost_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name=_("Precio de costo"),
        help_text=_("Costo de adquisición del producto"),
        validators=[MinValueValidator(0)]
    )

    category = models.ForeignKey(
        'category.Category',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='products',
        verbose_name=_("Categoría"),
        help_text=_("Categoría a la que pertenece el producto")
    )
    
    provider = models.ForeignKey(
        'provider.Provider',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="%(class)s_main_products",  # Cambiado a un nombre único
        verbose_name=_("Proveedor"),
        help_text=_("Proveedor principal del producto")
    )
    
    main_image = models.ImageField(
        upload_to='productos/main/',
        null=True,
        blank=True,
        verbose_name=_("Imagen principal"),
        help_text=_("Imagen representativa principal del producto")
    )
    
    class Meta:
        abstract = True
    
    def __str__(self):
        return f"{self.name} {self.bar_code}"
    
    def get_images(self):
        """
        Obtiene todas las imágenes del producto (principal + adicionales)
        """
        images = []
        if self.main_image:
            images.append({
                'type': 'main',
                'image': self.main_image,
                'order': 0
            })
            
        return images
    
    @property
    def in_stock(self):
        """Verifica si hay stock disponible en alguna ubicación"""
        return self.total_stock > 0
    
    @property
    def needs_restock(self):
        """Usar get_model para evitar importación circular"""
        from django.apps import apps
        InventoryItem = apps.get_model('inventory', 'InventoryItem')
        return InventoryItem.objects.filter(
            product=self,
            quantity__lte=F('min_quantity')
        ).exists()
    
    @property
    def total_stock(self):
        """Calcula el stock total sumando todas las ubicaciones"""
        from apps.inventory.models import InventoryItem
        total = InventoryItem.objects.filter(
            product=self
        ).aggregate(total_stock=Sum('quantity'))['total_stock']
        return total if total is not None else 0
    
    @property
    def stock_by_location(self):
        """Obtiene el stock desglosado por ubicación"""
        from apps.inventory.models import InventoryItem
        items = InventoryItem.objects.filter(product=self).select_related('location')
        
        return {
            item.location.name: {
                'quantity': item.quantity,
                'min_quantity': item.min_quantity,
                'max_quantity': item.max_quantity,
                'needs_restock': item.needs_restock,
                'overstock': item.overstock
            }
            for item in items
        }
        

class InventoryItemBase(BaseModel, AuditModel):
    """
    Clase abstracta base para items de inventario
    """
    quantity = models.IntegerField(
        default=0,
        verbose_name=_("Cantidad"),
        help_text=_("Cantidad disponible en esta ubicación")
    )
    
    min_quantity = models.IntegerField(
        default=0,
        verbose_name=_("Cantidad mínima"),
        help_text=_("Cantidad mínima requerida en esta ubicación")
    )
    
    max_quantity = models.IntegerField(
        default=0,
        verbose_name=_("Cantidad máxima"),
        help_text=_("Cantidad máxima permitida en esta ubicación")
    )
    
    flooor = models.CharField(
        max_length=50,
        blank=True,
        verbose_name=_("Piso"),
        help_text=_("Piso o Escalera donde se encuentra el producto")
    )
    
    aisle = models.CharField(
        max_length=50,
        blank=True,
        verbose_name=_("Pasillo"),
        help_text=_("Pasillo donde se encuentra el producto")
    )
    
    shelf = models.CharField(
        max_length=50,
        blank=True,
        verbose_name=_("Estante"),
        help_text=_("Estante donde se encuentra el producto")
    )
    
    bin = models.CharField(
        max_length=50,
        blank=True,
        verbose_name=_("Contenedor"),
        help_text=_("Contenedor donde se encuentra el producto")
    )
    
    columnn = models.CharField(
        max_length=50,
        blank=True,
        verbose_name=_("Columna"),
        help_text=_("Columna donde se encuentra el producto")
    )
    
    last_restocked = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name=_("Último reabastecimiento"),
        help_text=_("Fecha y hora del último reabastecimiento")
    )
    
    
    
    class Meta:
        abstract = True
    
    @property
    def needs_restock(self):
        """Verifica si necesita reabastecimiento"""
        return self.quantity <= self.min_quantity
    
    @property
    def overstock(self):
        """Verifica si hay exceso de stock"""
        return self.quantity > self.max_quantity > 0
    
    def update_quantity(self, new_quantity, user=None):
        """
        SOLO actualiza la cantidad - NO maneja lógica de inventario
        """
        if new_quantity < 0:
            raise ValidationError(_("La cantidad no puede ser negativa."))
        
        old_quantity = self.quantity
        
        # Si no hay cambio, no hacer nada
        if new_quantity == old_quantity:
            return
        
        # Actualizar la cantidad
        self.quantity = new_quantity
        
        # Registrar el cambio si se proporciona un usuario
        if user and hasattr(self, 'record_changes'):
            self.record_changes('quantity', old_quantity, new_quantity)
            if hasattr(self, 'user_modification'):
                self.user_modification = user
        
        self.save()
    
    def delete(self, using=None, keep_parents=False):
        """
        Sobrescribir delete para devolver el stock al inventario
        """
        # Devolver la cantidad completa al inventario antes de eliminar
        if self.quantity > 0:
            self._update_inventory(-self.quantity)  # Negativo para devolver
        
        # Llamar al hard_delete para eliminación física
        return self.hard_delete()

    def add_quantity(self, quantity, user=None):
        """Añadir cantidad al stock existente"""
        if quantity < 0:
            raise ValidationError(_("No se puede añadir una cantidad negativa."))
        self.update_quantity(self.quantity + quantity, user)

    def remove_quantity(self, quantity, user=None):
        """Remover cantidad del stock existente"""
        if quantity < 0:
            raise ValidationError(_("No se puede remover una cantidad negativa."))
        if self.quantity - quantity < 0:
            raise ValidationError(_("No hay suficiente stock para remover esta cantidad."))
        self.update_quantity(self.quantity - quantity, user)
    
    def delete(self, using=None, keep_parents=False):
        """
        Sobrescribir delete - SOLO eliminación física
        NO devolver stock al inventario aquí
        """
        return self.hard_delete()


class CartBase(BaseModel, AuditModel):
    """
    Clase abstracta base para carritos de compras
    """
    # Campo para UUID único del carrito
    cart_uuid = models.UUIDField(
        default=uuid4,
        editable=False,
        unique=True,
        verbose_name=_("UUID único del carrito"),
        help_text=_("Identificador único global para el carrito")
    )

    total_items = models.IntegerField(
        default=0,
        verbose_name=_("Total de Items"),
        help_text=_("Cantidad total de items en el carrito")
    )

    total_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0.00,
        verbose_name=_("Precio Total"),
        help_text=_("Precio total del carrito")
    )

    is_active = models.BooleanField(
        default=True,
        verbose_name=_("Carrito Activo"),
        help_text=_("Indica si el carrito está activo")
    )
    
    closed_at = models.DateTimeField(
        null=True, 
        blank=True,
        verbose_name=_("Carrito Cerrado"),
        help_text=_("Indica si el carrito está cerrado")
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name=_("Fecha de expiración"),
        help_text=_("Fecha y hora en que el carrito expirará automáticamente")
    )
    
    class Meta:
        abstract = True
    
    @property
    def uuid_cart(self):
        """Retorna el UUID del carrito como string"""
        return str(self.cart_uuid)
    
    def update_totals(self):
        """
        Actualiza los totales del carrito basado en los items.
        Este método DEBE ser implementado en la clase concreta.
        """
        raise NotImplementedError("Las subclases deben implementar update_totals")
    
    def is_expired(self):
        """Verifica si el carrito ha expirado"""
        if self.expires_at:
            return timezone.now() > self.expires_at
        return False
    
    def clean(self):
        """Validaciones del modelo"""
        if self.total_items < 0:
            raise ValidationError(_("El total de items no puede ser negativo"))
        
        if self.total_price < 0:
            raise ValidationError(_("El precio total no puede ser negativo"))
        
        super().clean()
    
    def save(self, *args, **kwargs):
        """Sobrescribir save para agregar validaciones"""
        self.clean()
        
        # Establecer fecha de expiración si no existe
        if not self.expires_at and not self.pk:
            self.expires_at = timezone.now() + timezone.timedelta(days=30)
        
        super().save(*args, **kwargs)
        

class OrderBase(BaseModel, AuditModel):
    """Clase abstracta base para órdenes"""
    
    order_uuid = models.UUIDField(
        unique=True, 
        default=uuid4, 
        editable=False,
        db_index=True
    )
    
    total_amount = models.DecimalField(
        max_digits=12, 
        decimal_places=2, 
        validators=[MinValueValidator(0)],
        default=0
    )
    
    subtotal = models.DecimalField(
        max_digits=12, 
        decimal_places=2, 
        validators=[MinValueValidator(0)],
        default=0
    )

    total_discount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0)],
        default=0
    )

    total_items = models.IntegerField(
        default=0,
        verbose_name=_("Total de Items"),
        help_text=_("Cantidad total de items en la orden")
    )
    
    total_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0.00,
        verbose_name=_("Precio Total"),
        help_text=_("Precio total de la orden")
    )
    tax_amount = models.DecimalField(  # Si lo necesitas, mantenerlo
        max_digits=12, 
        decimal_places=2, 
        validators=[MinValueValidator(0)],
        default=0
    )
    
    notes = models.TextField(blank=True, null=True)
    
    class Meta:
        abstract = True    


class OrderItemBase(BaseModel, AuditModel):
    """
    Clase abstracta base para items de órdenes
    """
    quantity = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
        verbose_name=_("Cantidad"),
        help_text=_("Cantidad del producto en la orden")
    )

    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name=_("Precio Unitario"),
        help_text=_("Precio unitario en el momento de crear la orden")
    )

    base_unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
        verbose_name=_("Precio base"),
        help_text=_("Precio unitario antes de descuentos manuales")
    )

    additional_discount_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(20)],
        verbose_name=_("Descuento adicional (%)"),
        help_text=_("Descuento adicional aplicado por el vendedor")
    )

    additional_discount_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
        verbose_name=_("Valor descuento adicional"),
        help_text=_("Valor descontado por unidad")
    )

    class Meta:
        abstract = True

    def get_total_price(self):
        """Calcula el precio total para este item"""
        return self.quantity * self.unit_price


class OrderHistoryBase(BaseModel, AuditModel):
    """Historial de cambios de estado de la orden"""
    
    notes = models.TextField(blank=True, null=True)
    
    class Meta:
        abstract = True
        

class ClientBase(BaseModel, AuditModel):
    """
    Clase abstracta base para clientes.
    Contiene campos y comportamientos comunes a todos los tipos de cliente.
    """

    # Información de contacto principal
    email = models.EmailField(
        unique=True,
        verbose_name=_("Correo electrónico"),
        help_text=_("Correo electrónico principal del cliente"),
        validators=[EmailValidator(_("Ingrese un correo válido."))]
    )

    phone = models.CharField(
        max_length=10,
        verbose_name=_("Teléfono"),
        help_text=_("Número de teléfono principal (formato internacional)"),
    )

    # Tipo de cliente (polimórfico, para facilitar consultas)
    client_type = models.CharField(
        max_length=20,
        choices=(
            ('individual', _('Persona Natural')),
            ('company', _('Empresa')),
        ),
        verbose_name=_("Tipo de cliente"),
        help_text=_("Indica si es persona natural o empresa")
    )

    # Estado
    is_active = models.BooleanField(
        default=True,
        verbose_name=_("Activo"),
        help_text=_("Indica si el cliente está activo en el sistema")
    )

    # Línea de crédito
    credit_limit = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        verbose_name=_("Límite de crédito"),
        help_text=_("Máximo saldo pendiente permitido (0 = no aplica crédito)")
    )

    payment_terms = models.PositiveIntegerField(
        default=0,
        verbose_name=_("Días de crédito"),
        help_text=_("Plazo en días para pago (0 = pago de contado)")
    )

    class Meta:
        abstract = True
        indexes = [
            models.Index(fields=['email']),
            models.Index(fields=['phone']),
            models.Index(fields=['client_type', 'is_active']),
        ]
        verbose_name = _("Cliente base")
        verbose_name_plural = _("Clientes base")

    def __str__(self):
        return self.get_full_name() or self.email

    @property
    def get_full_name(self):
        """
        Método abstracto que debe ser implementado por las subclases.
        Retorna el nombre completo o razón social.
        """
        raise NotImplementedError(_("Las subclases deben implementar get_full_name()"))

    @property
    def has_credit(self):
        """Verifica si el cliente tiene línea de crédito habilitada."""
        return self.credit_limit > 0

    @property
    def total_debt(self):
        try:
            Order = apps.get_model('order', 'Order')
            if Order is None:
                return 0
        except LookupError:
            return 0
        total = Order.objects.filter(
            client=self,
            payment_type='credit',
            is_paid=False
        ).aggregate(total=Sum('total_amount'))['total']
        return total or 0

    @property
    def available_credit(self):
        
        """Crédito disponible = límite - deuda."""
        return self.credit_limit - self.total_debt
    
    def can_make_order(self, order_amount):
        """
        Verifica si el cliente puede realizar un pedido por cierto monto.
        Retorna (bool, mensaje).
        """
        if not self.is_active:
            return False, _("Cliente inactivo")

        if self.credit_limit == 0:
            return True, _("Cliente de contado")

        if self.available_credit >= order_amount:
            return True, _("Crédito suficiente")
        else:
            return False, _("Crédito insuficiente. Disponible: {}").format(self.available_credit)
        
        
