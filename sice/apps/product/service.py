from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from decimal import Decimal, ROUND_HALF_UP
'''
class PriceService:
    """
    Servicio para manejar lógica de precios según el rol del usuario
    """
    
    @staticmethod
    def calculate_price_for_user(product, user):
        """
        Calcula el precio del producto según el rol del usuario
        """
        print(f"🔍 DEBUG PriceService - Usuario: {user.username}")
        print(f"🔍 DEBUG PriceService - Tiene perfil: {hasattr(user, 'profile')}")
        
        if not user or not hasattr(user, 'profile'):
            print(f"🔍 DEBUG - Sin perfil, usando retail_price: {product.retail_price}")
            return product.retail_price
        
        profile = user.profile
        
        # DEBUG: Imprimir todos los atributos del perfil
        print(f"🔍 DEBUG Perfil - is_seller_tt: {getattr(profile, 'is_seller_tt', 'NO EXISTE')}")
        print(f"🔍 DEBUG Perfil - is_seller: {getattr(profile, 'is_seller', 'NO EXISTE')}")
        print(f"🔍 DEBUG Perfil - is_seller_executive: {getattr(profile, 'is_seller_executive', 'NO EXISTE')}")
        print(f"🔍 DEBUG Perfil - role: {getattr(profile, 'role', 'NO EXISTE')}")
        
        # Vendedor T&T: 20% de descuento
        if profile.is_seller_tt:
            discounted_price = PriceService._apply_discount(product.retail_price, 20)
            print(f"🔍 DEBUG - Aplicando 20% descuento T&T: {product.retail_price} -> {discounted_price}")
            return discounted_price
        
        # Vendedor estándar: precio normal
        elif profile.is_seller:
            print(f"🔍 DEBUG - Vendedor normal, precio retail: {product.retail_price}")
            return product.retail_price
        
        # Vendedor ejecutivo: puede ver precio normal
        elif profile.is_seller_executive:
            print(f"🔍 DEBUG - Vendedor ejecutivo, precio retail: {product.retail_price}")
            return product.retail_price
        
        # Otros roles: precio normal
        else:
            print(f"🔍 DEBUG - Otro rol, precio retail: {product.retail_price}")
            return product.retail_price
    
    @staticmethod
    def _apply_discount(price, discount_percentage):
        """
        Aplica un descuento porcentual al precio
        """
        if not price:
            return price
        
        from decimal import Decimal, ROUND_HALF_UP
        discount_factor = Decimal(1 - discount_percentage / 100)
        discounted_price = price * discount_factor
        
        # Redondear a 2 decimales
        return discounted_price.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    
'''

class PriceService:
    """
    Servicio para manejar lógica de precios según el rol del usuario
    """
    
    #@staticmethod
    #def calculate_price_for_user(product, user):
    #    """
    #    Calcula el precio del producto según el rol del usuario
    #    """
    #    #print(f"🎯 PRICE_SERVICE_LLAMADO - Usuario: {user.username}")
    #    #print(f"🎯 PRICE_SERVICE_LLAMADO - Producto: {product.name}, Precio: {product.retail_price}")
    #    
    #    # TEMPORAL: Forzar descuento del 20% para testing
    #    #print(f"🎯 TEMPORAL: Aplicando 20% de descuento forzado")
    #    from decimal import Decimal, ROUND_HALF_UP
    #    discounted_price = product.retail_price * Decimal('0.8')
    #    discounted_price = discounted_price.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    #    #print(f"🎯 TEMPORAL: {product.retail_price} -> {discounted_price}")
    #    
    #    return discounted_price    
    
    @staticmethod
    def can_user_modify_price(user):
        """
        Determina si el usuario puede modificar precios
        """
        if not user or not hasattr(user, 'profile'):
            return False
        
        profile = user.profile
        # Lógica para determinar permisos de modificación de precios
        # Por ejemplo: solo administradores o vendedores ejecutivos
        return profile.is_seller_executive or user.is_superuser
        
