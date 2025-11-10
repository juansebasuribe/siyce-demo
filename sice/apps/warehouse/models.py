from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.base.models import AuditModel
from apps.base.models import BaseModel
from apps.warehouse.types import LocationType


class Location(BaseModel, AuditModel):
    """
    Modelo para representar diferentes ubicaciones físicas
    """
    name = models.CharField(
        max_length=255,
        verbose_name=_("Nombre de la ubicación"),
        help_text=_("Nombre descriptivo de la ubicación")
    )
    
    code = models.CharField(
        max_length=50,
        unique=True,
        verbose_name=_("Código de ubicación"),
        help_text=_("Código único para identificar la ubicación")
    )
    
    type = models.CharField(
        max_length=20,
        choices=LocationType.choices,
        default=LocationType.WAREHOUSE,
        verbose_name=_("Tipo de ubicación"),
        help_text=_("Tipo de ubicación (almacén, bodega, etc.)")
    )
    
    address = models.TextField(
        blank=True,
        verbose_name=_("Dirección"),
        help_text=_("Dirección física de la ubicación")
    )
    
    contact_person = models.CharField(
        max_length=255,
        blank=True,
        verbose_name=_("Persona de contacto"),
        help_text=_("Persona responsable de esta ubicación")
    )
    
    contact_phone = models.CharField(
        max_length=50,
        blank=True,
        verbose_name=_("Teléfono de contacto"),
        help_text=_("Número de teléfono de contacto")
    )
    
    contact_email = models.EmailField(
        blank=True,
        verbose_name=_("Email de contacto"),
        help_text=_("Email de contacto")
    )
    
    is_active = models.BooleanField(
        default=True,
        verbose_name=_("Activa"),
        help_text=_("Indica si la ubicación está activa y operativa")
    )
    
    capacity = models.IntegerField(
        null=True,
        blank=True,
        verbose_name=_("Capacidad"),
        help_text=_("Capacidad total de almacenamiento en unidades")
    )
    
    notes = models.TextField(
        blank=True,
        verbose_name=_("Notas"),
        help_text=_("Notas adicionales sobre la ubicación")
    )
    
    class Meta:
        verbose_name = _("Ubicación")
        verbose_name_plural = _("Ubicaciones")
        ordering = ['name']
    
    def __str__(self):
        return f"{self.name} ({self.code}) - {self.get_type_display()}"
    
    @property
    def current_capacity_usage(self):
        """Calcula el porcentaje de uso de la capacidad"""
        if not self.capacity:
            return 0
        
        total_stock = sum(item.quantity for item in self.inventory_items.all())
        return (total_stock / self.capacity) * 100

