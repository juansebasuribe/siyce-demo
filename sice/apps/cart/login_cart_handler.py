# apps/cart/login_cart_handler.py
from django.utils import timezone
from django.db import transaction
from .models import Cart

class LoginCartHandler:
    """
    Handler MUY simple para crear carritos en login - SIN DEPENDENCIAS
    """
    
    @staticmethod
    @transaction.atomic
    def create_fresh_cart(user):
        """
        Crea un carrito NUEVO para el usuario, cerrando cualquier carrito existente
        """
        #print(f"🎯 Creando carrito nuevo para: {user.username}")
        
        # 1. Cerrar todos los carritos activos existentes
        active_carts = Cart.objects.filter(user=user, is_active=True)
        closed_count = active_carts.count()
        
        if closed_count > 0:
            #print(f"🔒 Cerrando {closed_count} carritos existentes")
            for cart in active_carts:
                cart.is_active = False
                cart.closed_at = timezone.now()
                cart.save()
        
        # 2. Crear NUEVO carrito
        new_cart = Cart.objects.create(user=user, is_active=True)
        #print(f"✅ NUEVO carrito creado: {new_cart.cart_uuid}")
        
        return new_cart
    
    @staticmethod
    def should_create_cart(user):
        """
        Determina si se debe crear carrito para este usuario
        """
        # Verificar por campo 'role' si existe
        if hasattr(user, 'role'):
            return user.role in ['seller', 'seller_tt', 'seller_executive']
        
        # Si no existe role, verificar por nombre de usuario
        username_lower = user.username.lower()
        seller_indicators = ['seller', 'vendedor', 'ventas']
        
        if any(indicator in username_lower for indicator in seller_indicators):
            return True
        
        # Por defecto, asumir que es seller si no es staff/admin
        return not (getattr(user, 'is_staff', False) or getattr(user, 'is_superuser', False))