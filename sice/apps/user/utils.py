from django.contrib.auth import get_user_model

def user_can_access_cart(user):
    """
    Verifica si el usuario puede acceder a las funcionalidades del carrito
    """
    if not user or not user.is_authenticated:
        return False
    
    if not hasattr(user, 'profile'):
        return False
    
    return (user.profile.is_seller or 
            user.profile.is_editor or 
            user.profile.is_supervisor or 
            user.profile.is_administrator)

def user_can_modify_cart(user):
    """
    Verifica si el usuario puede modificar el carrito.
    ACTUALIZADO: Incluye vendedores T&T
    """
    if not user.is_authenticated:
        return False
    
    if hasattr(user, 'profile'):
        profile = user.profile
        # ✅ INCLUIR vendedores T&T
        return (profile.is_seller or 
                profile.is_seller_tt or  # ✅ NUEVO
                profile.is_seller_executive or 
                profile.is_editor or 
                profile.is_supervisor or 
                profile.is_administrator)
    
    return False

def get_user_role(user):
    """
    Obtiene el rol del usuario como string
    """
    if hasattr(user, 'profile'):
        return user.profile.role
    return None

def is_user_seller_or_above(user):
    """
    Verifica si el usuario es vendedor o rol superior
    """
    return user_can_access_cart(user)

def user_has_warehouse_access(user, warehouse):
    """Verifica si un usuario tiene acceso a una warehouse específica"""
    from apps.warehouse_roles.models import WarehouseAssignment
    
    return WarehouseAssignment.objects.filter(
        user=user,
        warehouse=warehouse
    ).exists()

def get_user_warehouses(user):
    """Obtiene todas las warehouses a las que tiene acceso un usuario"""
    from apps.warehouse_roles.models import WarehouseAssignment
    
    return [assignment.warehouse for assignment in 
            WarehouseAssignment.objects.filter(user=user).select_related('warehouse')]
    
def is_seller_user(user):
    """
    Determina si un usuario es seller de manera segura
    """
    if not user or not user.is_authenticated:
        return False
    
    # Método 1: Verificar campo 'role' si existe
    if hasattr(user, 'role'):
        return user.role in ['seller', 'seller_tt', 'seller_executive']
    
    # Método 2: Verificar grupos
    if hasattr(user, 'groups'):
        seller_groups = user.groups.filter(name__in=['seller', 'seller_tt', 'seller_executive'])
        if seller_groups.exists():
            return True
    
    # Método 3: Verificar por nombre de usuario o email
    seller_indicators = ['seller', 'vendedor', 'sales']
    username_lower = user.username.lower()
    if any(indicator in username_lower for indicator in seller_indicators):
        return True
        
    # Método 4: Si no es staff ni superuser, asumir que es seller
    return not (user.is_staff or user.is_superuser)