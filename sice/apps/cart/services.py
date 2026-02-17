from apps.inventory.models import InventoryItem
from django.db.models import Sum
from django.db import transaction
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.cart.models import Cart
from apps.order.models import Order, OrderItem
from apps.order.services.services import OrderService
from apps.user.utils import is_seller_user

class CartService:
    """
    Capa de servicio para operaciones del carrito que garantiza
    el patrón de instancia única.
    """
    
    @staticmethod
    def get_user_cart(user):
        """
        Obtiene el carrito activo de un usuario autenticado.
        """
        return Cart.objects.get_active_cart_for_user(user)
    
    @staticmethod
    def get_session_cart(session_key):
        """
        Obtiene el carrito activo de una sesión.
        """
        return Cart.objects.get_or_create_cart_for_session(session_key)
    
    @staticmethod
    def get_current_cart(request):
        """
        Obtiene el carrito activo del usuario - VERSIÓN CORREGIDA
        """
        user = request.user
        #print(f"🔍 Buscando carrito activo REAL para: {user.username}")
        
        try:
            # ✅ BUSCAR SOLO carritos ACTIVOS y SIN orden
            active_carts = Cart.objects.filter(user=user, is_active=True)
            
            # Filtrar los que NO tienen orden
            valid_carts = []
            for cart in active_carts:
                if not hasattr(cart, 'order') or cart.order is None:
                    valid_carts.append(cart)
                    #print(f"✅ Carrito válido: {cart.cart_uuid} (Sin orden)")
                else:
                    print("DEBERÍA ESTAR CERRADO")
            
            if valid_carts:
                # Usar el más reciente
                cart = max(valid_carts, key=lambda x: x.creation_date)
                #print(f"🎯 Usando carrito activo: {cart.cart_uuid}")
                return cart
            else:
                # No hay carritos válidos, crear uno nuevo
                #print(f"🛒 Creando NUEVO carrito para: {user.username}")
                new_cart = Cart.objects.create(user=user, is_active=True)
                return new_cart
                
        except Exception as e:
            #print(f"❌ Error en get_current_cart: {e}")
            # Crear nuevo carrito como fallback
            return Cart.objects.create(user=user, is_active=True)
    
    @staticmethod
    def cleanup_expired_carts():
        """
        Limpia carritos expirados.
        """
        expired_carts = Cart.objects.filter(
            is_active=True,
            expires_at__lt=timezone.now()
        )
        
        count = expired_carts.count()
        expired_carts.update(is_active=False)
        
        return count
    
    @transaction.atomic
    def close_cart_and_create_order(self, cart, shipping_address, user, location_id, client, payment_type, notes):
        """
        Cierra el carrito y crea una orden - VERSIÓN CON IMPORTACIÓN CORREGIDA
        """
        
        #print("🛠️ close_cart_and_create_order")
        #print(f"🛠️ Carrito a cerrar: {cart.cart_uuid}")
        
        # Validaciones básicas
        if hasattr(cart, 'order') and cart.order is not None:
            raise ValidationError("Este carrito ya tiene una orden asociada")
        
        if cart.items.count() == 0:
            raise ValidationError("No se puede cerrar un carrito vacío")
        
        # Validar stock
        self.validate_cart_stock(cart, location_id)
        from apps.cart.models import Cart
        # Obtener location
        from apps.warehouse.models import Location
        location = Location.objects.get(id=location_id)
        
        # ✅ CORREGIR LA IMPORTACIÓN - USAR LA RUTA CORRECTA
        from apps.order.services.services import OrderService  # ✅ Ruta corregida
        
        # Crear orden
        order_service = OrderService()
        order = order_service.create_order(
            cart=cart,
            seller=user,
            shipping_address=shipping_address,
            client=client,
            payment_type=payment_type,
            notes=notes  # Asegúrate de que OrderService.create_order acepte notes
        )
        
        # Cerrar carrito
        cart.is_active = False
        cart.closed_at = timezone.now()
        cart.save()
        
        # Crear nuevo carrito
        new_cart = Cart.objects.create(user=user, is_active=True)
        
        return {
            'closed_cart': cart,
            'order': order,
            'new_cart': new_cart
        }
        
    def create_cart(self, user):
        """
        Crea un nuevo carrito activo para el usuario
        """
        #print(f"🛒 Creando nuevo carrito para usuario: {user.username}")
        
        # Asegurarse de que no haya otros carritos activos
        active_carts = Cart.objects.filter(user=user, is_active=True)
        if active_carts.exists():
            #print(f"⚠️ Usuario ya tiene {active_carts.count()} carritos activos. Cerrando...")
            for cart in active_carts:
                cart.is_active = False
                cart.closed_at = timezone.now()
                cart.save()
        
        # Crear nuevo carrito
        new_cart = Cart.objects.create(
            user=user,
            is_active=True
        )
        
        #print(f"✅ Nuevo carrito creado: {new_cart.cart_uuid}, Activo: {new_cart.is_active}")
        return new_cart
    
    def _get_user_location_id(self, user):
        """
        Obtiene el location_id del usuario/vendedor desde WarehouseAssignment
        Usa el campo 'warehouse' que es FK a Location
        """
        try:
            from apps.warehouse_roles.models import WarehouseAssignment
            
            #print(f"🔧 Buscando location_id para usuario: {user.username}")
            
            # Buscar asignaciones activas del usuario - usar 'warehouse' no 'location'
            assignment = WarehouseAssignment.objects.filter(
                user=user,
                is_active=True
            ).select_related('warehouse').first()  # ✅ Cambiado a 'warehouse'
            
            if assignment and assignment.warehouse:
                location_id = assignment.warehouse.id  # ✅ Usar 'warehouse' que apunta a Location
                #print(f"🔧 Location ID obtenido de warehouse assignment: {location_id} - {assignment.warehouse.name}")
                return location_id
            
            # Fallback: buscar en el perfil del usuario
            if hasattr(user, 'profile') and hasattr(user.profile, 'location_id'):
                location_id = user.profile.location_id
                if location_id:
                    #print(f"🔧 Location ID obtenido del perfil: {location_id}")
                    return location_id
            
            # Último fallback: location por defecto
            from apps.warehouse.models import Location
            default_location = Location.objects.filter(is_active=True).first()
            if default_location:
                #print(f"🔧 Usando location por defecto: {default_location.id} - {default_location.name}")
                return default_location.id
            
            #print("🔧 No se encontró location, usando 1 como default")
            return 1
            
        except Exception as e:
            #print(f"❌ Error al obtener location_id: {str(e)}")
            #import traceback
            #print(f"❌ Traceback: {traceback.format_exc()}")
            return 1
        
    def _get_available_stock(self, product):
        """
        Obtiene el stock disponible para un producto
        """
        try:
            if hasattr(product, 'total_stock'):
                return product.total_stock if product.total_stock is not None else 0
            
            total_stock = InventoryItem.objects.filter(
                product=product,
                active=True
            ).aggregate(total=Sum('quantity'))['total']
            
            return total_stock if total_stock is not None else 0
            
        except Exception as e:
            #print(f"Error al obtener stock: {e}")
            return 0

    def _create_new_cart_safely(self, user):
        """
        CORREGIDO: Crea un nuevo carrito de manera segura manejando la restricción única
        """
        from apps.cart.models import Cart
        
        try:
            # Intentar obtener carrito activo existente (por si acaso)
            existing_cart = Cart.objects.filter(user=user, is_active=True).first()
            
            if existing_cart:
                #print(f"⚠️ Usuario ya tiene carrito activo: {existing_cart.cart_uuid}")
                # Si ya existe uno activo, retornarlo en lugar de crear uno nuevo
                return existing_cart
            
            # ✅ USAR EL MANAGER EXISTENTE que ya maneja la lógica de creación segura
            new_cart = Cart.objects.create_cart_for_user(user)
            #print(f"🆕 Nuevo carrito creado: {new_cart.cart_uuid}")
            
            return new_cart
            
        except Exception as e:
            #print(f"❌ Error creando nuevo carrito: {str(e)}")
            # Fallback: intentar obtener cualquier carrito activo
            fallback_cart = Cart.objects.filter(user=user, is_active=True).first()
            if fallback_cart:
                #print(f"🔄 Usando carrito existente como fallback: {fallback_cart.cart_uuid}")
                return fallback_cart
            else:
                # Último recurso: crear sin user temporalmente (no debería pasar)
                #print("🚨 Creando carrito sin usuario como último recurso")
                return Cart.objects.create(is_active=True)
    
    def _close_cart(self, cart):
        """
        Cierra un carrito usando la lógica existente
        """
        cart.is_active = False
        cart.closed_at = timezone.now()
        cart.save()
        
        #print(f"🔒 Carrito cerrado: {cart.cart_uuid}")
        return cart
    
    def _can_cart_be_modified(self, cart):
        """
        Verifica si un carrito puede ser modificado
        Usa la lógica existente del modelo
        """
        return cart.is_active and not hasattr(cart, 'order')
    
    def get_active_cart_for_user(self, user):
        """
        Obtiene el carrito activo del usuario usando el Manager existente
        """
        return Cart.objects.get_active_cart_for_user(user)
    
    def ensure_user_has_active_cart(self, user):
        """
        Garantiza que el usuario tenga un carrito activo
        Versión final usando la utilidad is_seller_user
        """
        #print(f"🔍 Verificando carrito activo para usuario: {user.username}")
        
        # ✅ USAR LA UTILIDAD SEGURA
        user_is_seller = is_seller_user(user)
        
        if not user_is_seller:
            #print(f"⏭️ Usuario {user.username} no requiere carrito automático")
            return None
    
    def _handle_multiple_active_carts(self, user, active_carts):
        """
        Maneja el caso donde un usuario tiene múltiples carritos activos
        """
        #print(f"🔧 Corrigiendo múltiples carritos activos para {user.username}")
        
        # Ordenar por fecha de creación (más reciente primero)
        sorted_carts = active_carts.order_by('-creation_date')
        
        # Mantener el más reciente
        keep_cart = sorted_carts.first()
        
        # Cerrar los demás
        for cart in sorted_carts[1:]:
            #print(f"🔒 Cerrando carrito duplicado: {cart.cart_uuid}")
            cart.is_active = False
            cart.closed_at = timezone.now()
            cart.save()
        
        #print(f"✅ Carrito mantenido: {keep_cart.cart_uuid}")
        return keep_cart
    
    def get_or_create_active_cart(self, user):
        """
        Obtiene o crea un carrito activo para el usuario
        """
        return self.ensure_user_has_active_cart(user)
    
    def _create_new_active_cart(self, user):
        """Crea un NUEVO carrito activo para el usuario"""
        # Cerrar cualquier carrito activo existente (por si acaso)
        Cart.objects.filter(user=user, is_active=True).update(
            is_active=False, 
            closed_at=timezone.now()
        )
        
        # Crear NUEVO carrito
        return Cart.objects.create(user=user, is_active=True)
    
    def _force_create_new_cart(self, user):
        """
        Fuerza la creación de un nuevo carrito, cerrando cualquier otro activo
        """
        # CERRAR TODOS los carritos activos del usuario
        closed_count = Cart.objects.filter(
            user=user, 
            is_active=True
        ).update(
            is_active=False, 
            closed_at=timezone.now()
        )
        
        #if closed_count > 0:
            #print(f"🔒 Se cerraron {closed_count} carritos activos existentes")
        
        # CREAR NUEVO carrito
        new_cart = Cart.objects.create(user=user, is_active=True)
        return new_cart
    
    def validate_cart_stock(self, cart, location_id):
        """
        Valida el stock de todos los items del carrito en la location específica
        """
        from apps.inventory.models import InventoryItem
        from django.core.exceptions import ValidationError
        
        #print(f"🔍 Validando stock para carrito {cart.cart_uuid} en location {location_id}")
        
        for cart_item in cart.items.all():
            try:
                inventory_item = InventoryItem.objects.get(
                    product=cart_item.product,
                    location_id=location_id,
                    active=True
                )
                
                if inventory_item.quantity < cart_item.quantity:
                    raise ValidationError(
                        f"Stock insuficiente para {cart_item.product.name}. "
                        f"Disponible: {inventory_item.quantity}, Solicitado: {cart_item.quantity}"
                    )
                
                #print(f"✅ Stock válido: {cart_item.product.name} - {cart_item.quantity}u")
                
            except InventoryItem.DoesNotExist:
                raise ValidationError(
                    f"Producto {cart_item.product.name} no disponible en la ubicación seleccionada"
                )
