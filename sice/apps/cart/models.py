from decimal import Decimal, ROUND_HALF_UP

from django.db import models
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.exceptions import MultipleObjectsReturned
from django.core.exceptions import ObjectDoesNotExist
from django.db.models import Sum, F, Value, DecimalField
from django.core.validators import MinValueValidator, MaxValueValidator

from apps.base.models import AuditModel
from apps.base.models import BaseModel
from apps.base.models import CartBase
from apps.product.models import Product

User = get_user_model()

class CartManager(models.Manager):
    """
    Manager personalizado para el modelo Cart con métodos específicos
    para garantizar una única instancia por usuario.
    """
    
    def get_active_cart_for_user(self, user):
        """
        Obtiene el carrito activo para un usuario.
        Si no existe, crea uno nuevo.
        """
        if not user or not user.is_authenticated:
            raise ValueError("Se requiere un usuario autenticado")
        
        try:
            # Intentar obtener el carrito activo existente
            cart = self.get(user=user, is_active=True)
            
            # Verificar si el carrito ha expirado
            if cart.is_expired():
                cart.is_active = False
                cart.save()
                # Crear uno nuevo
                return self.create_cart_for_user(user)
                
            return cart
            
        except ObjectDoesNotExist:
            # No existe carrito activo, crear uno nuevo
            return self.create_cart_for_user(user)
            
        except MultipleObjectsReturned:
            # Caso de error: múltiples carritos activos
            carts = self.filter(user=user, is_active=True).order_by('-creation_date')
            active_cart = carts.first()
            
            # Desactivar los demás
            for cart in carts[1:]:
                cart.is_active = False
                cart.save()
            
            return active_cart
    
    def create_cart_for_user(self, user):
        """
        CORREGIDO: Crea un nuevo carrito para un usuario manejando restricción única
        """
        if not user or not user.is_authenticated:
            raise ValueError("Se requiere un usuario autenticado")
        
        #print(f"🔍 Creando carrito para usuario: {user.username}")
        
        # ✅ PRIMERO: Verificar si ya existe un carrito activo
        existing_active = self.filter(user=user, is_active=True).first()
        if existing_active:
            #print(f"⚠️ Usuario {user.username} ya tiene carrito activo: {existing_active.cart_uuid}")
            return existing_active
        
        # ✅ SEGUNDO: Si existe un carrito inactivo, reactivarlo y limpiarlo
        existing_inactive = self.filter(user=user, is_active=False).order_by('-creation_date').first()
        if existing_inactive:
            #print(f"🔄 Reactivando carrito inactivo: {existing_inactive.cart_uuid}")
            existing_inactive.is_active = True
            existing_inactive.closed_at = None
            existing_inactive.total_items = 0
            existing_inactive.total_price = 0.00
            # Limpiar items existentes
            existing_inactive.items.all().delete()
            existing_inactive.save()
            return existing_inactive
        
        # ✅ TERCERO: Crear nuevo carrito
        #print(f"🆕 Creando NUEVO carrito para usuario: {user.username}")
        cart = self.create(
            user=user,
            total_items=0,
            total_price=0.00,
            is_active=True,
            expires_at=timezone.now() + timezone.timedelta(days=1)
        )
        
        return cart
    
    def get_or_create_cart_for_session(self, session_key):
        """
        Obtiene o crea un carrito para una sesión no autenticada.
        """
        if not session_key:
            raise ValueError("Se requiere una clave de sesión")
        
        try:
            cart = self.get(session_key=session_key, is_active=True)
            
            # Verificar expiración
            if cart.is_expired():
                cart.is_active = False
                cart.save()
                return self.create_cart_for_session(session_key)
                
            return cart
            
        except ObjectDoesNotExist:
            return self.create_cart_for_session(session_key)
    
    def create_cart_for_session(self, session_key):
        """
        Crea un nuevo carrito para una sesión.
        """
        return self.create(
            session_key=session_key,
            total_items=0,
            total_price=0.00,
            is_active=True,
            expires_at=timezone.now() + timezone.timedelta(days=7)
        )
    
    def migrate_session_cart_to_user(self, session_key, user):
        """
        Migra un carrito de sesión a un usuario autenticado.
        """
        if not user.is_authenticated:
            raise ValueError("Se requiere un usuario autenticado")
        
        try:
            # Buscar carrito de sesión
            session_cart = self.get(session_key=session_key, is_active=True)
            
            # Verificar si el usuario ya tiene un carrito activo
            try:
                user_cart = self.get(user=user, is_active=True)
                
                # Combinar los items del carrito de sesión con el del usuario
                self._merge_carts(session_cart, user_cart)
                
                # Desactivar el carrito de sesión
                session_cart.is_active = False
                session_cart.save()
                
                return user_cart
                
            except ObjectDoesNotExist:
                # El usuario no tiene carrito, asignarle el de sesión
                session_cart.user = user
                session_cart.session_key = None
                session_cart.expires_at = timezone.now() + timezone.timedelta(days=1)
                session_cart.save()
                
                return session_cart
                
        except ObjectDoesNotExist:
            # No hay carrito de sesión, crear uno nuevo para el usuario
            return self.create_cart_for_user(user)
    
    def _merge_carts(self, source_cart, target_cart):
        """
        Fusiona los items de dos carritos.
        """
        for source_item in source_cart.items.all():
            try:
                # Intentar encontrar el mismo producto en el carrito destino
                target_item = target_cart.items.get(product=source_item.product)
                # Sumar las cantidades
                target_item.quantity += source_item.quantity
                target_item.save()
            except CartItem.DoesNotExist:
                # El producto no existe en el carrito destino, moverlo
                source_item.cart = target_cart
                source_item.save()
        
        # Actualizar totales del carrito destino
        target_cart.update_totals()

class Cart(CartBase):
    """
    Modelo concreto para carritos de compras con garantía de instancia única por usuario
    """
    # Este campo garantiza la unicidad a nivel de base de datos
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='carts',
        null=True,
        blank=True,
        verbose_name=_("Usuario propietario del carrito"),
        help_text=_("Usuario autenticado propietario del carrito")
    )

    # Para usuarios no autenticados
    session_key = models.CharField(
        max_length=40,
        blank=True,
        null=True,
        unique=True,
        verbose_name=_("Clave de sesión"),
        help_text=_("Clave de sesión para carritos de usuarios no autenticados")
    )

    notes = models.TextField(
        blank=True,
        verbose_name=_("Notas del carrito"),
        help_text=_("Notas o comentarios sobre el carrito")
    )

    # Usar el manager personalizado
    objects = CartManager()

    class Meta:
        verbose_name = _("Carrito de Compras")
        verbose_name_plural = _("Carritos de Compras")
        constraints = [
            models.CheckConstraint(
                check=models.Q(user__isnull=False) | models.Q(session_key__isnull=False),
                name='cart_has_owner_or_session'
            ),
            # ✅ NUEVA CONSTRAINT: Solo un carrito activo por usuario
            models.UniqueConstraint(
                fields=['user'],
                condition=models.Q(is_active=True),
                name='unique_active_cart_per_user'
            )
        ]
    
    def __str__(self):
        """Representación en string del carrito"""
        owner = self.user.username if self.user else f"Sesión: {self.session_key}"
        return f"Carrito {self.uuid_cart} - {owner}"
    
    def clean(self):
        """Validaciones adicionales"""
        super().clean()
        
        # Validar que tenga usuario O session_key, pero no ambos
        if self.user and self.session_key:
            raise ValidationError(_("El carrito no puede tener usuario y clave de sesión simultáneamente"))
        
        if not self.user and not self.session_key:
            raise ValidationError(_("El carrito debe tener un usuario o una clave de sesión"))
    
    def save(self, *args, **kwargs):
        """Sobrescribir save para garantizar consistencia"""
        self.clean()
        
        # Establecer fecha de expiración si no existe
        if not self.expires_at:
            if self.user:
                self.expires_at = timezone.now() + timezone.timedelta(days=1)
            else:
                self.expires_at = timezone.now() + timezone.timedelta(days=7)
        
        super().save(*args, **kwargs)
    
    def update_totals(self):
        """
        Implementación concreta de update_totals
        Actualiza los totales del carrito basado en los items
        """
        # Calcular total de items y precio total
        aggregation = self.items.aggregate(
            total_items=Coalesce(Sum('quantity'), Value(0)),
            total_price=Coalesce(
                Sum(F('quantity') * F('unit_price')), 
                Value(0.00, output_field=DecimalField(max_digits=12, decimal_places=2))
            )
        )
        
        self.total_items = aggregation['total_items']
        self.total_price = aggregation['total_price']
        self.save(update_fields=['total_items', 'total_price', 'update_date'])
    
    # En apps/cart/models.py - método add_item - agregar debug extendido
    def add_item(self, product, quantity=1, replace_quantity=False, unit_price=None, user=None):
        """
        Agrega un item al carrito SIN actualizar el inventario.
        """
        #print(f"🎯 INICIANDO add_item - Carrito: {self.id}, Producto: {product.name}")
        
        if quantity <= 0:
            raise ValidationError(_("La cantidad debe ser mayor a 0"))

        # Verificar que el producto tenga retail_price
        if not hasattr(product, 'retail_price') or product.retail_price is None:
            raise ValidationError(_("El producto no tiene un precio de venta asignado"))

        from apps.cart.utils import user_can_modify_prices

        # ✅ Determinar el precio unitario final
        final_unit_price = unit_price if unit_price is not None else product.retail_price
        price_was_modified = False

        # ✅ Solo marcar como modificado si es seller_executive y el precio es diferente al retail
        if unit_price is not None and user and user_can_modify_prices(user) and unit_price != product.retail_price:
            price_was_modified = True
            #print(f"✅ Precio modificado manualmente por seller_executive: {product.retail_price} -> {final_unit_price}")
        else:
            # Para descuentos automáticos (como T&T) no se marca como modificado
            price_was_modified = False

        #print(f"🛒 Agregando producto al carrito: {product.name}")
        #print(f"💰 Precio retail: {product.retail_price}, Precio final: {final_unit_price}")
        #print(f"🔧 Precio modificado manualmente: {'Sí' if price_was_modified else 'No'}")

        try:
            # Intentar obtener o crear el CartItem
            cart_item, created = CartItem.objects.get_or_create(
                cart=self,
                product=product,
                defaults={
                    'quantity': quantity,
                    'unit_price': final_unit_price,
                    'base_unit_price': final_unit_price,
                    'additional_discount_percent': Decimal('0.00'),
                    'additional_discount_amount': Decimal('0.00'),
                    'user_modification': user if price_was_modified else None
                }
            )
            
            #print(f"✅ CartItem obtenido/creado: ID {cart_item.id}, Creado: {created}")
            
            if not created:
                #print(f"🔄 CartItem ya existente - Cantidad anterior: {cart_item.quantity}")
                if replace_quantity:
                    cart_item.quantity = quantity
                    #print(f"🔄 Reemplazando cantidad: {quantity}")
                else:
                    cart_item.quantity += quantity
                    #print(f"🔄 Sumando cantidad: {cart_item.quantity - quantity} + {quantity} = {cart_item.quantity}")
                
                # ✅ SIEMPRE actualizar el precio cuando se proporciona unit_price
                if unit_price is not None:
                    old_price = cart_item.unit_price
                    cart_item.unit_price = final_unit_price
                    cart_item.base_unit_price = final_unit_price
                    #print(f"✅ Actualizando precio: {old_price} -> {final_unit_price}")
                    
                    # Solo actualizar user_modification si es modificación manual
                    if price_was_modified:
                        cart_item.user_modification = user
                        #print(f"✅ Registrando modificación por: {user.username}")
                
                        #print(f"🔄 Registrando modificación por: {user.username}")
                
                cart_item.save()
                #print(f"✅ CartItem guardado - ID: {cart_item.id}")
            else:
                print("CartItem")

            # Actualizar totales del carrito
            #print("🔄 Actualizando totales del carrito...")
            self.update_totals()
            #print(f"✅ Totales actualizados - Items: {self.total_items}, Precio: {self.total_price}")

            return cart_item
            
        except Exception as e:
            #print(f"❌ ERROR en add_item: {str(e)}")
            import traceback
            #print(f"❌ Traceback: {traceback.format_exc()}")
            raise ValidationError(f"Error al agregar item al carrito: {str(e)}")
        
    def force_close(self):
        """
        Fuerza el cierre del carrito
        """
        #print(f"🔒 FORZANDO CIERRE del carrito: {self.cart_uuid}")
        self.is_active = False
        self.closed_at = timezone.now()
        self.save(update_fields=['is_active', 'closed_at', 'update_date'])
        
        # Verificar
        self.refresh_from_db()
        if self.is_active:
            raise Exception("❌ NO SE PUDO CERRAR EL CARRITO")
        
        #print(f"✅ Carrito CERRADO: {self.cart_uuid}")
        return True

class CartItem(BaseModel, AuditModel):
    """
    Modelo para items individuales en el carrito
    """
    MAX_MANUAL_DISCOUNT = Decimal('20.00')

    cart = models.ForeignKey(
        Cart,
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name=_("Carrito"),
        help_text=_("Carrito al que pertenece este item")
    )
    
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='cart_items',
        verbose_name=_("Producto"),
        help_text=_("Producto en el carrito")
    )
    
    quantity = models.PositiveIntegerField(
        default=1,
        verbose_name=_("Cantidad"),
        help_text=_("Cantidad del producto en el carrito")
    )
    
    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name=_("Precio Unitario"),
        help_text=_("Precio unitario en el momento de agregar al carrito")
    )

    base_unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
        verbose_name=_("Precio base"),
        help_text=_("Precio unitario antes de aplicar descuentos manuales")
    )

    additional_discount_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[
            MinValueValidator(Decimal('0.00')),
            MaxValueValidator(MAX_MANUAL_DISCOUNT)
        ],
        verbose_name=_("Descuento adicional (%)"),
        help_text=_("Descuento adicional aplicado por el vendedor (0-20%)")
    )

    additional_discount_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
        verbose_name=_("Valor descuento adicional"),
        help_text=_("Valor descontado por unidad producto")
    )
    
    additional_discount_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
        verbose_name=_("Valor descuento adicional"),
        help_text=_("Valor descontado por unidad producto")
    )

    class Meta:
        verbose_name = _("Item de carrito")
        verbose_name_plural = _("Items de carrito")
        unique_together = (('cart', 'product'),)
        
    class Meta:
        verbose_name = _("Item del Carrito")
        verbose_name_plural = _("Items del Carrito")
        unique_together = ['cart', 'product']
        db_table = 'cart_items'
        indexes = [
            models.Index(fields=['cart', 'product']),
        ]
        
    def __str__(self):
        return f"{self.quantity} x {self.product.name} - {self.cart.uuid_cart}"
    
    def clean(self):
        """Validaciones del modelo"""
        if self.quantity <= 0:
            raise ValidationError(_("La cantidad debe ser mayor a 0"))
        
        # Establecer el precio unitario del producto si no está establecido
        if not self.unit_price:
            self.unit_price = self._get_product_price(self.product)
            if self.unit_price is None:
                raise ValidationError(_("El producto no tiene un precio de venta asignado"))
        
        if self.base_unit_price is None or self.base_unit_price < 0:
            self.base_unit_price = self.unit_price

        if self.additional_discount_percent and self.additional_discount_percent > self.MAX_MANUAL_DISCOUNT:
            raise ValidationError(_("El descuento adicional no puede superar el 20%"))

        super().clean()

    def _sync_discount_fields(self):
        """
        Garantiza coherencia entre precio base, descuento y precio final
        """
        base_price = self.base_unit_price or self.unit_price or Decimal('0.00')
        base_price = Decimal(base_price)
        self.base_unit_price = base_price

        percent = self.additional_discount_percent or Decimal('0.00')
        percent = Decimal(percent)
        percent = max(Decimal('0.00'), min(self.MAX_MANUAL_DISCOUNT, percent))
        self.additional_discount_percent = percent

        discount_amount = (base_price * (percent / Decimal('100'))).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        discount_amount = max(discount_amount, Decimal('0.00'))
        self.additional_discount_amount = discount_amount

        final_price = (base_price - discount_amount).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        if final_price < Decimal('0.00'):
            final_price = Decimal('0.00')
        self.unit_price = final_price

    def save(self, *args, **kwargs):
        """Sobrescribir save para agregar validaciones y actualizar precios"""
        self.clean()

        if not self.base_unit_price:
            self.base_unit_price = self.unit_price or Decimal('0.00')
        self._sync_discount_fields()
        
        # Si es un nuevo item, establecer el precio unitario actual del producto
        if not self.pk and not self.unit_price:
            self.unit_price = self._get_product_price(self.product)
            if self.unit_price is None:
                raise ValidationError(_("El producto no tiene un precio de venta asignado"))
        
        super().save(*args, **kwargs)
        
        # Actualizar totales del carrito después de guardar
        self.cart.update_totals()
    
    def _get_product_price(self, product):
        """
        Obtiene el precio del producto - específicamente retail_price
        """
        if hasattr(product, 'retail_price') and product.retail_price is not None:
            return product.retail_price
        
        # Si no tiene retail_price, retornar None para indicar error
        return None
    
    def get_total_price(self):
        """Calcula el precio total para este item"""
        return self.quantity * self.unit_price

    def set_additional_discount(self, percent):
        """
        Define el descuento adicional (0-20%) sin guardar el registro
        """
        if percent is None:
            percent = Decimal('0.00')
        percent = Decimal(str(percent))
        percent = max(Decimal('0.00'), min(self.MAX_MANUAL_DISCOUNT, percent))
        self.additional_discount_percent = percent
        return self.additional_discount_percent
    
    def update_quantity(self, new_quantity, user=None):
        """
        Actualiza la cantidad del item SIN afectar el inventario.
        El inventario se actualizará solo al confirmar la orden.
        """
        if new_quantity <= 0:
            # Si la cantidad es 0 o negativa, eliminar el item
            self.delete()
            return
        
        old_quantity = self.quantity
        self.quantity = new_quantity
        
        # Registrar el cambio si se proporciona un usuario
        if user:
            self.record_changes('quantity', old_quantity, new_quantity)
            self.user_modification = user
        
        self.save()
    
    def delete(self, using=None, keep_parents=False):
        """
        Sobrescribir delete para eliminación física SIN devolver stock al inventario.
        """
        # Llamar al hard_delete para eliminación física
        return self.hard_delete()
