from decimal import Decimal

from django.db import transaction, models
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from typing import Optional

from apps.order.models import Order, OrderItem, OrderHistory, OrderStatus
from apps.cart.utils import calculate_price_by_role

class OrderRepository:
    """Repository para operaciones de base de datos de Orders"""
    
    @transaction.atomic
    def create_order_from_cart(self, cart, seller, shipping_address, location):
        """Crea una orden a partir de un carrito - CON VALIDACIÓN MEJORADA"""
        
        # ✅ VALIDACIÓN EXTRA: Verificar que el carrito no tenga orden
        if hasattr(cart, 'order') and cart.order is not None:
            raise ValidationError(f"No se puede crear orden: el carrito {cart.cart_uuid} ya tiene la orden {cart.order.order_uuid}")
        
        if not cart.items.exists():
            raise ValidationError("No se puede crear orden con carrito vacío")
        
        #print(f"📦 Creando orden desde carrito con {cart.total_items} items")
        
        # Calcular totales desde el carrito
        total_items = cart.total_items
        cart_items = list(cart.items.select_related('product').all())
        subtotal = Decimal('0.00')
        discount_total = Decimal('0.00')
        total_amount = Decimal('0.00')

        for cart_item in cart_items:
            line_unit_price = cart_item.unit_price
            line_base_price = cart_item.base_unit_price or cart_item.unit_price
            subtotal += Decimal(line_base_price) * cart_item.quantity
            discount_total += (cart_item.additional_discount_amount or Decimal('0.00')) * cart_item.quantity
            total_amount += Decimal(line_unit_price) * cart_item.quantity
        
        # ✅ VERIFICAR SI YA EXISTE UNA ORDEN PARA ESTE CARRITO
        if Order.objects.filter(cart=cart).exists():
            existing_order = Order.objects.get(cart=cart)
            raise ValidationError(f"Ya existe una orden {existing_order.order_uuid} para este carrito")
        
        # Crear la orden
        order = Order.objects.create(
            cart=cart,
            seller=seller,
            location=location,
            shipping_address=shipping_address,
            total_items=total_items,
            total_price=total_amount,
            subtotal=subtotal,
            tax_amount=Decimal('0.00'),
            total_discount=discount_total,
            total_amount=total_amount
        )
        
        # Crear items de la orden
        for cart_item in cart_items:
            OrderItem.objects.create(
                order=order,
                product=cart_item.product,
                quantity=cart_item.quantity,
                unit_price=cart_item.unit_price,
                base_unit_price=cart_item.base_unit_price or cart_item.unit_price,
                additional_discount_percent=cart_item.additional_discount_percent or Decimal('0.00'),
                additional_discount_amount=cart_item.additional_discount_amount or Decimal('0.00'),
                product_name=cart_item.product.name,
                product_bar_code=cart_item.product.bar_code
            )
        #print(f"📋 Item añadido: {cart_item.product.name} x {cart_item.quantity}")
        
        # Registrar en historial
        OrderHistory.objects.create(
            order=order,
            new_status=OrderStatus.PENDING,
            notes="Orden creada desde carrito"
        )
        
        #print(f"✅ Orden {order.order_uuid} creada exitosamente")
        return order
    
    def _get_seller_location(self, seller):
        """Obtiene la location del seller desde WarehouseAssignment"""
        try:
            from apps.warehouse_roles.models import WarehouseAssignment
            
            #print(f"🔍 Buscando location para seller: {seller.username}")
            
            # Buscar la asignación activa más reciente
            assignment = WarehouseAssignment.objects.filter(
                user=seller,
                is_active=True
            ).select_related('warehouse', 'role').order_by('-assigned_date').first()
            
            if assignment:
                #print(f"✅ Location encontrada: {assignment.warehouse.name} (Rol: {assignment.role.name})")
                return assignment.warehouse
            
            # Si no tiene asignación, buscar una location por defecto
            from apps.warehouse.models import Location
            from apps.warehouse.types import LocationType
            
            default_location = Location.objects.filter(
                type=LocationType.WAREHOUSE, 
                active=True
            ).first()
            
            if default_location:
                #print(f"⚠️ Usando location por defecto: {default_location.name}")
                return default_location
            else:
                raise ValidationError("No se encontró una ubicación de bodega activa.")
                
        except Exception as e:
            #print(f"❌ Error obteniendo location del seller: {str(e)}")
            raise ValidationError(f"No se pudo determinar la ubicación del vendedor: {str(e)}")
    
    def get_order_by_uuid(self, order_uuid):
        """Obtiene una orden por UUID"""
        try:
            return Order.objects.select_related(
                'seller', 'cart', 'location'
            ).prefetch_related(
                'items__product'
            ).get(order_uuid=order_uuid)
        except Order.DoesNotExist:
            return None
    
    def get_user_orders(self, user, status=None):
        """Obtiene órdenes de un usuario (seller) con filtro opcional por estado"""
        queryset = Order.objects.filter(seller=user).select_related('cart', 'location')
        if status:
            queryset = queryset.filter(status=status)
        return queryset.order_by('-creation_date')
    
    def update_order_status(self, order, new_status, notes=None):
        """Actualiza el estado de una orden y registra en historial"""
        old_status = order.status
        order.status = new_status

        now = timezone.now()
        if new_status == OrderStatus.PROCESSING:
            order.processed_date = now
        elif new_status == OrderStatus.SHIPPED:
            order.shipped_date = now
        elif new_status == OrderStatus.DELIVERED:
            order.delivered_date = now

        order.save()

        OrderHistory.objects.create(
            order=order,
            old_status=old_status,
            new_status=new_status,
            notes=notes or f"Estado cambiado: {old_status} → {new_status}"
        )
        
        return order
    
    def get_order_by_identifier(self, identifier):
        """
        Obtiene una orden por UUID o ID
        Args:
            identifier: Puede ser UUID (string) o ID (entero)
        """
        try:
            # Intentar como UUID primero
            try:
                return Order.objects.select_related(
                    'seller', 'cart', 'location'
                ).prefetch_related(
                    'items__product'
                ).get(order_uuid=identifier)
            except (Order.DoesNotExist, ValueError):
                # Si no funciona como UUID, intentar como ID
                return Order.objects.select_related(
                    'seller', 'cart', 'location'
                ).prefetch_related(
                    'items__product'
                ).get(id=identifier)
                
        except Order.DoesNotExist:
            return None
    
    def get_order_with_details(self, identifier):
        """Obtiene una orden con todos los detalles relacionados"""
        try:
            return Order.objects.select_related(
                'seller', 'cart', 'location'
            ).prefetch_related(
                'items__product',
                'history'
            ).get(order_uuid=identifier)
        except (Order.DoesNotExist, ValueError):
            # Intentar por ID
            try:
                return Order.objects.select_related(
                    'seller', 'cart', 'location'
                ).prefetch_related(
                    'items__product',
                    'history'
                ).get(id=identifier)
            except Order.DoesNotExist:
                return None


class OrderItemRepository:
    """Repository para operaciones de OrderItem"""
    
    def get_order_items(self, order):
        """Obtiene todos los items de una orden"""
        return OrderItem.objects.filter(order=order).select_related('product')
    
    def get_order_item_by_id(self, item_id):
        """Obtiene un item de orden por ID"""
        try:
            return OrderItem.objects.get(id=item_id)
        except OrderItem.DoesNotExist:
            return None
