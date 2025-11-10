from rest_framework import permissions

class IsOperator(permissions.BasePermission):
    """
    Permiso para verificar si el usuario tiene rol de operador
    Los operadores pueden listar y ver en detalle
    """
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        # Verificar si el usuario tiene perfil y es operador
        if hasattr(request.user, 'profile'):
            return request.user.profile.is_operator
        
        return False

    def has_object_permission(self, request, view, obj):
        # Para operadores, solo permitir métodos seguros (GET, HEAD, OPTIONS)
        return request.method in permissions.SAFE_METHODS


class IsEditor(permissions.BasePermission):
    """
    Permiso para verificar si el usuario tiene rol de editor
    Los editores pueden crear y modificar proveedores y categorías
    """
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        # Verificar si el usuario tiene perfil y es editor o superior
        if hasattr(request.user, 'profile'):
            return (request.user.profile.is_editor or 
                    request.user.profile.is_supervisor or 
                    request.user.profile.is_administrator)
        
        return False


class IsSupervisor(permissions.BasePermission):
    """
    Permiso para verificar si el usuario tiene rol de supervisor
    Los supervisores pueden realizar todas las operaciones
    """
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        # Verificar si el usuario tiene perfil y es supervisor o administrador
        if hasattr(request.user, 'profile'):
            return (request.user.profile.is_supervisor or 
                    request.user.profile.is_administrator)
        
        return False


class IsSupervisorOrAdmin(permissions.BasePermission):
    """
    Permiso personalizado que solo permite acceso a supervisores y administradores
    """
    def has_permission(self, request, view):
        if not request.user.is_authenticated or not hasattr(request.user, 'profile'):
            return False
            
        return (request.user.profile.is_supervisor or 
                request.user.profile.is_administrator)

        
class IsSeller(permissions.BasePermission):
    """
    Permiso para verificar si el usuario tiene rol de vendedor.
    Los vendedores pueden acceder solo a las funcionalidades del carrito.
    """
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        # Verificar si el usuario tiene perfil y es vendedor
        if hasattr(request.user, 'profile'):
            return request.user.profile.is_seller
        
        return False

    def has_object_permission(self, request, view, obj):
        # Los vendedores tienen los mismos permisos a nivel de objeto
        return self.has_permission(request, view)


class IsSellerTT(permissions.BasePermission):
    """
    Permiso para verificar si el usuario tiene rol de vendedor T&T
    """
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        if hasattr(request.user, 'profile'):
            return request.user.profile.is_seller_tt
        
        return False

    def has_object_permission(self, request, view, obj):
        return self.has_permission(request, view)


class IsSellerExecutive(permissions.BasePermission):
    """
    Permiso para verificar si el usuario tiene rol de vendedor ejecutivo
    """
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        if hasattr(request.user, 'profile'):
            return request.user.profile.is_seller_executive
        
        return False

    def has_object_permission(self, request, view, obj):
        return self.has_permission(request, view)
 
   
class PermissionsByRole(permissions.BasePermission):
    """
    Permiso personalizado que aplica diferentes reglas según el método HTTP y el rol
    """
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        if not hasattr(request.user, 'profile'):
            return False
        
        # Vendedores pueden acceder a todas las operaciones del carrito
        if (request.user.profile.is_seller or 
            request.user.profile.is_seller_tt or 
            request.user.profile.is_seller_executive):
            return True
        
        # Operadores solo pueden ver (GET)
        if request.user.profile.is_operator:
            return request.method in permissions.SAFE_METHODS
        
        # Editores pueden crear y modificar (POST, PUT, PATCH)
        if request.user.profile.is_editor:
            return request.method in ['GET', 'POST', 'PUT', 'PATCH', 'HEAD', 'OPTIONS']
        
        # Supervisores y administradores pueden hacer todo
        if request.user.profile.is_supervisor or request.user.profile.is_administrator:
            return True
        
        return False

    def has_object_permission(self, request, view, obj):
        # Aplicar las mismas reglas a nivel de objeto
        return self.has_permission(request, view)
    

class IsSellerOrHigher(permissions.BasePermission):
    """
    Permiso para vendedores y roles superiores (editor, supervisor, administrador)
    """
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        if not hasattr(request.user, 'profile'):
            return False
        
        # Vendedores y roles superiores pueden acceder
        return (request.user.profile.is_seller or 
                request.user.profile.is_seller_tt or 
                request.user.profile.is_seller_executive or
                request.user.profile.is_editor or 
                request.user.profile.is_supervisor or 
                request.user.profile.is_administrator)

    def has_object_permission(self, request, view, obj):
        return self.has_permission(request, view)


class CartPermissions(permissions.BasePermission):
    """
    Permisos específicos para las operaciones del carrito.
    Los vendedores pueden hacer todo en el carrito.
    Los operadores solo pueden ver.
    Los editores, supervisores y administradores pueden hacer todo.
    """
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        if not hasattr(request.user, 'profile'):
            return False
        
        # Vendedores, editores, supervisores y administradores tienen acceso completo
        if (request.user.profile.is_seller or 
            request.user.profile.is_seller_tt or 
            request.user.profile.is_seller_executive or
            request.user.profile.is_editor or 
            request.user.profile.is_supervisor or 
            request.user.profile.is_administrator):
            return True
        
        # Operadores solo pueden ver (GET, HEAD, OPTIONS)
        if request.user.profile.is_operator:
            return request.method in permissions.SAFE_METHODS
        
        return False

    def has_object_permission(self, request, view, obj):
        return self.has_permission(request, view)
    
class CanModifyProductPrice(permissions.BasePermission):
    """
    Permiso especial para modificar precios de productos
    Solo vendedores ejecutivos y roles superiores pueden modificar precios
    """
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        if not hasattr(request.user, 'profile'):
            return False
        
        # ✅ Solo vendedores ejecutivos y superiores pueden modificar precios
        return (request.user.profile.is_seller_executive or
                request.user.profile.is_editor or 
                request.user.profile.is_supervisor or 
                request.user.profile.is_administrator)
        
class CanViewProductLocations(permissions.BasePermission):
    """
    Permiso para ver ubicaciones de productos.
    Todos los roles pueden acceder EXCEPTO vendedor T&T.
    """
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        # Verificar si el usuario tiene perfil
        if not hasattr(request.user, 'profile'):
            return False
        
        # ✅ DENEGAR acceso a vendedor T&T
        if request.user.profile.is_seller_tt:
            return False
        
        # ✅ PERMITIR acceso a todos los demás roles
        return (request.user.profile.is_seller or
                request.user.profile.is_seller_executive or
                request.user.profile.is_operator or
                request.user.profile.is_editor or
                request.user.profile.is_supervisor or
                request.user.profile.is_administrator)

    def has_object_permission(self, request, view, obj):
        return self.has_permission(request, view)