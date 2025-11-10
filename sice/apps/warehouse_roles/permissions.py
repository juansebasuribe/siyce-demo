from django.core.exceptions import ObjectDoesNotExist
from rest_framework import permissions
from .models import WarehouseAssignment

def warehouse_permission_factory(role_type):
    """Factory function para crear permisos específicos de warehouse"""
    if role_type == 'administrator':
        return IsGlobalAdministrator
    
    class SpecificWarehousePermission(HasWarehouseRole):
        def __init__(self):
            super().__init__(role_type)
    
    return SpecificWarehousePermission

class IsGlobalAdministrator(permissions.BasePermission):
    """
    Permiso para verificar si el usuario es administrador global
    """
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        
        try:
            return hasattr(request.user, 'profile') and request.user.profile.is_administrator
        except ObjectDoesNotExist:
            return False
        
class HasWarehouseRole(permissions.BasePermission):
    """
    Permiso mejorado para verificar roles específicos en un warehouse
    """
    def __init__(self, role_type):
        self.role_type = role_type
        super().__init__()

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        
        # Administradores y supervisores globales tienen acceso completo
        if self._is_global_admin_or_supervisor(request.user):
            return True
        
        # Obtener el warehouse de la solicitud
        warehouse = self._get_warehouse_from_request(request, view)
        if not warehouse:
            # Para operaciones que no requieren un warehouse específico,
            # verificar si el usuario tiene el rol en cualquier warehouse
            return self._has_any_warehouse_role(request.user, self.role_type)
        
        # Verificar si el usuario tiene el rol requerido en este warehouse
        return self._has_warehouse_role(request.user, warehouse, self.role_type)
    
    def _is_global_admin_or_supervisor(self, user):
        """Verificar si el usuario es admin o supervisor global"""
        try:
            return hasattr(user, 'profile') and (
                user.profile.is_supervisor or user.profile.is_administrator
            )
        except ObjectDoesNotExist:
            return False
    
    def _has_warehouse_role(self, user, warehouse, role_type):
        """
        Verifica si un usuario tiene un rol específico en un warehouse
        """
        
        return WarehouseAssignment.objects.filter(
            user=user,
            warehouse=warehouse,
            role__role_type=role_type,
            is_active=True
        ).exists()
    
    def _get_warehouse_from_request(self, request, view):
        """
        Extrae el warehouse ID de la solicitud de manera robusta
        """
        from apps.warehouse.models import Location
        
        warehouse_id = (
            view.kwargs.get('warehouse_id') or 
            view.kwargs.get('pk') or
            request.query_params.get('warehouse_id') or
            (request.data.get('warehouse') if hasattr(request, 'data') else None) or
            (request.data.get('warehouse_id') if hasattr(request, 'data') else None) or
            (request.data.get('location') if hasattr(request, 'data') else None) or
            (request.data.get('location_id') if hasattr(request, 'data') else None)
        )
        
        if not warehouse_id:
            return None
        
        try:
            return Location.objects.get(id=warehouse_id, is_active=True)
        except (Location.DoesNotExist, ValueError):
            return None

# Permisos específicos predefinidos
IsWarehouseEditor = warehouse_permission_factory('editor')
IsWarehouseOperator = warehouse_permission_factory('operator')
IsWarehouseManager = warehouse_permission_factory('manager')
IsWarehouseSeller = warehouse_permission_factory('warehouse_seller')
