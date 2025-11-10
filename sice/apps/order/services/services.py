from django.contrib.auth import get_user_model
from django.db import transaction
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from typing import List, Optional
from django.utils import timezone


from apps.order.services.pdf_service import OrderPDFService

User = None

def get_user_model_lazy():
    """Obtiene el modelo User de manera perezosa para evitar importaciones circulares"""
    global User
    if User is None:
        User = get_user_model()
    return User

from apps.cart.models import Cart
from apps.order.models import Order, OrderItem, OrderHistory, OrderStatus
from apps.inventory.models import InventoryItem, InventoryMovement, MovementType
from apps.order.repositories import OrderRepository, OrderItemRepository


class OrderService:
    """Service para la logica de negocio de Ordenes"""
    
    def __init__(self):
        self.order_repository = OrderRepository()
        self.order_item_repository = OrderItemRepository()
    
    @transaction.atomic
    def create_order(self, cart, seller, shipping_address):  # âœ… SOLO 3 parÃ¡metros
        """
        Crea una nueva orden - VERSION CORREGIDA
        """
        UserModel = get_user_model_lazy()
        
        if not isinstance(seller, UserModel):
            raise ValidationError("El seller debe ser una instancia de User")
        
        print(f"Iniciando CREACION de orden para carrito: {cart.cart_uuid}")
        print(f"eller: {seller.username}")
        
        # Validaciones pre-orden
        self._validate_cart_for_order(cart)
        
        # âœ… OBTENER LOCATION DEL SELLER (no recibirla como parÃ¡metro)
        location = self.order_repository._get_seller_location(seller)
        print(f"Location asignada automaticamente: {location.name}")
        
        # Verificar stock disponible en la location del seller
        self._check_inventory_availability(cart, location)
        
        # Crear la orden
        order = self.order_repository.create_order_from_cart(
            cart=cart,
            seller=seller,
            shipping_address=shipping_address,
            location=location  # âœ… Pasar la location obtenida internamente
        )
        
        print(f"Orden creada: {order.order_uuid}")
        
        # No confirmar automaticamente; supervisor debe confirmar
        return order
    
    def _validate_cart_for_order(self, cart):
        """Valida que el carrito sea valido para crear una orden"""
        if not cart.items.exists():
            raise ValidationError("El carrito esta vacio")
        
        # âœ… VALIDACIÃ“N MEJORADA: Verificar si ya existe orden para este carrito
        if hasattr(cart, 'order') and cart.order is not None:
            raise ValidationError("Este carrito ya tiene una orden asociada")
    
    def _check_inventory_availability(self, cart, location):
        """Verifica que haya suficiente stock en la location especifica"""
        print(f"Verificando stock en location: {location.name}")
        
        for cart_item in cart.items.all():
            self._check_item_availability(cart_item, location)
    
    def _check_item_availability(self, order_item, location):
        """Verifica que haya stock suficiente para un item especifico en la location"""
        try:
            inventory_item = InventoryItem.objects.get(
                product=order_item.product,
                location=location,
                active=True
            )
            
            if inventory_item.quantity < order_item.quantity:
                raise ValidationError(
                    f"Stock insuficiente para {order_item.product.name}. "
                    f"Disponible: {inventory_item.quantity}, Solicitado: {order_item.quantity}"
                )
                
            print(f"Stock disponible: {inventory_item.quantity} unidades")
            
        except InventoryItem.DoesNotExist:
            raise ValidationError(
                f"Producto {order_item.product.name} no disponible en la ubicacion {location.name}"
            )
    
    def _update_inventory(self, order):
        """
        Actualiza el inventario cuando una orden es confirmada
        Crea movimientos de EXIT desde la location del seller
        """
        print(f" Actualizando inventario para orden {order.order_uuid}")
        
        try:
            for order_item in order.items.all():
                print(f"Procesando: {order_item.product.name} - {order_item.quantity} unidades")
                
                # Verificar stock disponible en la location del seller
                self._check_item_availability(order_item, order.location)
                
                # Crear movimiento de salida (EXIT) desde la location del seller
                movement = InventoryMovement.objects.create(
                    product=order_item.product,
                    from_location=order.location,
                    movement_type=MovementType.EXIT,
                    quantity=order_item.quantity,
                    reference_number=f"ORDER-{order.order_uuid}",
                    notes=f"Venta orden {order.order_uuid} - Cliente: {order.shipping_address}",
                    created_by=order.seller,
                    barcode_scanned=False
                )
                
                print(f"âœ… Movimiento creado: {movement.movement_code}")
                
            print(f"Inventario actualizado exitosamente para orden {order.order_uuid}")
            
        except Exception as e:
            print(f"Error actualizando inventario: {str(e)}")
            # Revertir la orden si falla el inventory
            order.status = OrderStatus.PENDING
            order.save()
            raise ValidationError(f"Error al actualizar inventario: {str(e)}")
    
    def confirm_order(self, order):
        """Confirma una orden pendiente y actualiza inventario"""
        if order.status != OrderStatus.PENDING:
            raise ValidationError("Solo se pueden confirmar ordenes pendientes")
        
        print(f"Confirmando orden: {order.order_uuid}")
        
        # Actualizar inventario
        self._update_inventory(order)
        
        return self.order_repository.update_order_status(
            order=order,
            new_status=OrderStatus.CONFIRMED,
            notes="Orden confirmada - Inventario actualizado"
        )
    
    def cancel_order(self, order, reason=None):
        """Cancela una orden y libera el inventory reservado"""
        if order.status not in [OrderStatus.PENDING, OrderStatus.CONFIRMED]:
            raise ValidationError(
                "Solo se pueden cancelar Ã³rdenes pendientes o confirmadas"
            )
        
        print(f"Cancelando orden {order.order_uuid}")
        
        # Si la orden estaba CONFIRMED, liberar inventory
        if order.status == OrderStatus.CONFIRMED:
            self._release_inventory(order)
        
        notes = f"Orden cancelada: {reason}" if reason else "Orden cancelada"
        cancelled_order = self.order_repository.update_order_status(
            order=order,
            new_status=OrderStatus.CANCELLED,
            notes=notes
        )
        
        print(f"Orden {order.order_uuid} cancelada exitosamente")
        return cancelled_order
    
    def _release_inventory(self, order):
        """
        Libera el inventory reservado para una orden cancelada
        Crea movimientos de ENTRY para devolver el stock
        """
        from apps.inventory.models import InventoryMovement, MovementType
        
        print(f"Liberando inventario para orden cancelada {order.order_uuid}")
        
        try:
            for order_item in order.items.all():
                # Crear movimiento de entrada (RETURN) para devolver stock
                movement = InventoryMovement.objects.create(
                    product=order_item.product,
                    to_location=order.location,
                    movement_type=MovementType.RETURN,
                    quantity=order_item.quantity,
                    reference_number=f"ORDER-CANCEL-{order.order_uuid}",
                    notes=f"Devolucion por cancelacionn de orden {order.order_uuid}",
                    created_by=order.seller,
                    barcode_scanned=False
                )
                
                print(f"Stock liberado: {order_item.quantity} x {order_item.product.name}")
                
            print(f"inventario liberado exitosamente para orden {order.order_uuid}")
            
        except Exception as e:
            print(f"Error liberando inventario: {str(e)}")
            raise ValidationError(f"Error al liberar inventario: {str(e)}")
    
    def get_order_details(self, order_uuid):
        """Obtiene detalles completos de una orden"""
        return self.order_repository.get_order_by_uuid(order_uuid)
    
    def get_user_order_history(self, user, status=None):
        """Obtiene el historial de ordenes de un usuario (seller)"""
        UserModel = get_user_model_lazy()
        if not isinstance(user, UserModel):
            raise ValidationError("El usuario debe ser una instancia de User")
        
        return list(self.order_repository.get_user_orders(user, status))
    
    def get_order_by_identifier(self, identifier):
        """Obtiene una orden por UUID o ID"""
        return self.order_repository.get_order_by_identifier(identifier)
    
    def get_order_with_details(self, identifier):
        """Obtiene una orden con todos los detalles"""
        return self.order_repository.get_order_with_details(identifier)
    
    def generate_order_pdf(self, order_identifier):
        """Genera PDF para una orden"""
        order = self.get_order_with_details(order_identifier)
        if not order:
            raise ValidationError("Orden no encontrada")
        
        return OrderPDFService.generate_order_pdf(order)


class OrderValidationService:
    """Service especializado en validaciones de ordenes"""
    
    @staticmethod
    def validate_order_transition(current_status, new_status):
        """Valida si una transicion de estado es permitida"""
        valid_transitions = {
            OrderStatus.PENDING: [OrderStatus.CONFIRMED, OrderStatus.CANCELLED],
            OrderStatus.CONFIRMED: [OrderStatus.PROCESSING, OrderStatus.CANCELLED],
            OrderStatus.PROCESSING: [OrderStatus.SHIPPED, OrderStatus.CANCELLED],
            OrderStatus.SHIPPED: [OrderStatus.DELIVERED, OrderStatus.CANCELLED],
            OrderStatus.DELIVERED: [],
            OrderStatus.CANCELLED: [],
            OrderStatus.REFUNDED: [],
        }
        
        return new_status in valid_transitions.get(current_status, [])
    
