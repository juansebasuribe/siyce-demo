# apps/cart/utils.py
from django.utils.translation import gettext_lazy as _
from decimal import Decimal

def calculate_price_by_role(product, user):
    """
    Calcula el precio del producto según el rol del usuario.
    - seller_tt: este precio lo pune el superusuario o manager
    - seller_executive: puede modificar precios manualmente
    - otros: precio retail normal
    """
    retail_price = product.retail_price
    wholesale_price = product.wholesale_price
    
    if not user or not user.is_authenticated:
        return retail_price
    
    user_role = get_user_main_role(user)
    
    # ✅ Vendedor T&T - 20% de aumento sobre el costo
    if user_role == 'seller_tt':
        cost_price = getattr(product, 'primary_cost_price', None) or getattr(product, 'cost_price', None)
        if not cost_price:
            cost_price = wholesale_price
        if not cost_price:
            return wholesale_price
        tat_price = Decimal(wholesale_price)
        return tat_price
    
    if user_role in ('seller', 'seller_executive'):
        cost_price = getattr(product, 'primary_cost_price', None) or getattr(product, 'cost_price', None)
        if not cost_price:
            cost_price = retail_price
        if not cost_price:
            return retail_price
        seller_price = Decimal(retail_price)
        return seller_price
    
    # Para otros roles, precio retail normal
    return retail_price

def get_user_main_role(user):
    """
    Obtiene el rol principal del usuario desde user.profile.role
    """
    if not user or not user.is_authenticated:
        return None
    
    # ✅ El rol está en user.profile.role
    try:
        if hasattr(user, 'profile') and user.profile:
            role = getattr(user.profile, 'role', None)
            return role
    except Exception as e:
        print("Error accediendo al profile")
    
    return None

def user_can_modify_cart(user):
    """
    Verifica si el usuario puede modificar el carrito
    """
    if not user or not user.is_authenticated:
        return False
    
    allowed_roles = [
        'editor', 
        'supervisor',
        'manager', 
        'seller',
        'seller_tt', 
        'seller_executive'
    ]
    user_role = get_user_main_role(user)
    return user_role in allowed_roles

def user_can_modify_prices(user):
    """
    Verifica si el usuario puede modificar precios
    SOLO seller_executive y manager pueden modificar precios
    """
    if not user or not user.is_authenticated:
        return False
    
    user_role = get_user_main_role(user)
    return user_role in ('seller_executive', 'manager')

def get_user_warehouse_roles(user):
    """
    Obtiene roles de warehouse (simplificado)
    """
    return []

def get_user_roles_info(user):
    """
    Información para debugging
    """
    if not user or not user.is_authenticated:
        return {'main_role': None, 'is_authenticated': False}
    
    main_role = get_user_main_role(user)
    
    return {
        'main_role': main_role,
        'is_authenticated': True,
        'username': user.username
    }
