from django.db import models
from django.conf import settings
from django.utils.translation import gettext_lazy as _

from apps.warehouse_roles.types import RoleTypesWarehouse

class WarehouseRole(models.Model):
    """
    Modelo para definir tipos de roles en warehouses
    """
    
    role_type = models.CharField(
        max_length=20,
        choices=RoleTypesWarehouse.choices,
        unique=True,
        verbose_name=_("Tipo de rol"),
        help_text=_("Tipo de rol en el warehouse")
    )
    
    name = models.CharField(
        max_length=100,
        verbose_name=_("Nombre del rol"),
        help_text=_("Nombre descriptivo del rol")
    )
    
    description = models.TextField(
        blank=True,
        verbose_name=_("Descripción"),
        help_text=_("Descripción detallada del rol")
    )
    
    class Meta:
        verbose_name = _("Rol de Warehouse")
        verbose_name_plural = _("Roles de Warehouse")
    
    def __str__(self):
        return self.name


class WarehouseAssignment(models.Model):
    """
    Modelo intermedio para asignar roles de warehouse a usuarios
    """
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='warehouse_assignments'
    )
    
    warehouse = models.ForeignKey(
        'warehouse.Location',
        on_delete=models.CASCADE,
        related_name='role_assignments'
    )
    
    role = models.ForeignKey(
        WarehouseRole,
        on_delete=models.CASCADE,
        related_name='assignments'
    )
    
    assigned_date = models.DateTimeField(
        auto_now_add=True,
        verbose_name=_("Fecha de asignación")
    )
    
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_warehouse_roles',
        verbose_name=_("Asignado por")
    )
    
    is_active = models.BooleanField(
        default=True,
        verbose_name=_("Activo"),
        help_text=_("Indica si la asignación está activa")
    )
    
    class Meta:
        verbose_name = _("Asignación de Warehouse")
        verbose_name_plural = _("Asignaciones de Warehouse")
        unique_together = ['user', 'warehouse', 'role']
    
    def __str__(self):
        return f"{self.user.username} - {self.warehouse.name} - {self.role.name}"
    
