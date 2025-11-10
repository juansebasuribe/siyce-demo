# apps/cart/cart_login_handler.py
from django.utils import timezone
from django.db import transaction
from .models import Cart

class CartLoginHandler:
    """
    Maneja la creación de carritos nuevos para usuarios seller al login
    SIN dependencias circulares
    """
    
    @staticmethod
    def is_seller_user(user):
        """
        Determina si un usuario es seller de manera segura
        """
        if not user or not user.is_authenticated:
            return False
        
        # Método 1: Verificar campo 'role' si existe
        if hasattr(user, 'role'):
            return user.role in ['seller', 'seller_tt', 'seller_executive']
        
        # Método 2: Verificar por nombre de usuario
        seller_indicators = ['seller', 'vendedor', 'ventas']
        username_lower = user.username.lower()
        if any(indicator in username_lower for indicator in seller_indicators):
            return True
        
        # Método 3: Si no es staff ni superuser, asumir que es seller
        return not (getattr(user, 'is_staff', False) or getattr(user, 'is_superuser', False))
    
    @transaction.atomic
    def create_fresh_cart_for_seller(self, user):
        """
        Crea un carrito NUEVO para seller, cerrando cualquier carrito existente
        """
        if not self.is_seller_user(user):
            #print(f"⏭️ {user.username} no es seller, no se crea carrito")
            return None
        
        #print(f"🎯 Creando NUEVO carrito para seller: {user.username}")
        
        # 1. Cerrar todos los carritos activos existentes
        active_carts = Cart.objects.filter(user=user, is_active=True)
        closed_count = active_carts.count()
        
        if closed_count > 0:
            #print(f"🔒 Cerrando {closed_count} carritos activos existentes")
            for cart in active_carts:
                cart.is_active = False
                cart.closed_at = timezone.now()
                cart.save()
                #print(f"   - Cerrado: {cart.cart_uuid}")
        
        # 2. Crear NUEVO carrito
        new_cart = Cart.objects.create(
            user=user,
            is_active=True
        )
        
        #print(f"✅ NUEVO carrito creado: {new_cart.cart_uuid}")
        return new_cart