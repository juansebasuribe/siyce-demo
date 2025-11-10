from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _
from django.core.validators import MinValueValidator
from django.core.validators import MaxValueValidator

from apps.base.models import ProductBase
from apps.base.models import ProductProviderRelationship

class ProductProviderRelationship(ProductProviderRelationship):
    """
    Implementación concreta de la relación producto-proveedor.
    """
    product = models.ForeignKey(
        'Product',
        on_delete=models.CASCADE,
        verbose_name=_("Producto"),
        related_name='provider_relationships'
    )
    
    class Meta:
        verbose_name = _("Relación Producto-Proveedor")
        verbose_name_plural = _("Relaciones Producto-Proveedor")
        unique_together = ['product', 'provider']

class Product(ProductBase):
    """
    Modelo concreto para productos que hereda de ProductBase.
    """
    
    # Relación muchos-a-muchos con proveedores a través de la tabla intermedia concreta
    providers = models.ManyToManyField(
        'provider.Provider',
        through=ProductProviderRelationship,
        related_name='products',  # Este se mantiene igual
        verbose_name=_("Proveedores"),
        help_text=_("Proveedores que suministran este producto")
    )
    
    class Meta:
        verbose_name = _("Producto")
        verbose_name_plural = _("Productos")
        ordering = ['name']
        indexes = [
            models.Index(fields=['bar_code']),
            models.Index(fields=['name']),
            models.Index(fields=['category', 'active']),
        ]
        
    def get_images(self):
        """
        Obtiene todas las imágenes del producto (principal + adicionales)
        """
        images = []
        
        # Imagen principal
        if self.main_image:
            images.append({
                'type': 'main',
                'image': self.main_image.url,
                'order': 0,
                'caption': _("Imagen principal")
            })
        
        # Imágenes adicionales
        additional_images = self.additional_images.filter(is_active=True).order_by('order')
        for img in additional_images:
            images.append({
                'type': 'additional',
                'image': img.image.url,
                'order': img.order,
                'caption': img.caption,
                'id': img.id
            })
        
        return images
    
    def has_max_images(self):
        """
        Verifica si el producto ya tiene el máximo de imágenes permitidas
        """
        return self.additional_images.filter(is_active=True).count() >= 3
    
    @property
    def all_images(self):
        """
        Propiedad para acceder a todas las imágenes
        """
        return self.get_images()
    
    @property
    def profit_margin(self):
        """Calcula el margen de ganancia del producto basado en el proveedor principal"""
        primary_cost = self.primary_cost_price
        if primary_cost and self.retail_price:
            return ((self.retail_price - primary_cost) / primary_cost) * 100
        return 0
    
    @property
    def primary_provider(self):
        """Obtiene el proveedor principal del producto"""
        try:
            relationship = self.provider_relationships.get(is_primary=True)
            return relationship.provider
        except ProductProviderRelationship.DoesNotExist:
            # Si no hay proveedor principal, devolver el primero o None
            if self.provider_relationships.exists():
                return self.provider_relationships.first().provider
            # Fallback al proveedor asignado directamente al producto
            if self.provider_id:
                return self.provider
            return None
    
    @property
    def primary_cost_price(self):
        """Obtiene el precio de costo del proveedor principal"""
        try:
            relationship = self.provider_relationships.get(is_primary=True)
            return relationship.cost_price
        except ProductProviderRelationship.DoesNotExist:
            # Si no hay proveedor principal, devolver el costo del primer proveedor o 0
            if self.provider_relationships.exists():
                return self.provider_relationships.first().cost_price
            # Fallback al precio de costo del producto
            return self.cost_price or 0
    
    @property
    def profit_margin(self):
        """Calcula el margen de ganancia del producto basado en el proveedor principal"""
        primary_cost = self.primary_cost_price
        if primary_cost and self.retail_price:
            return ((self.retail_price - primary_cost) / primary_cost) * 100
        return 0
    
    @property
    def profit_value(self):
        """Calcula el valor de ganancia por unidad basado en el proveedor principal"""
        primary_cost = self.primary_cost_price
        if primary_cost and self.retail_price:
            return self.retail_price - primary_cost
        return 0
    
    def add_provider(self, provider, cost_price, lead_time=0, minimum_order_quantity=1, is_primary=False):
        """
        Método auxiliar para añadir un proveedor al producto
        """
        # Si se marca como principal, quitar el flag de principal de otros proveedores
        if is_primary:
            self.provider_relationships.update(is_primary=False)
        
        relationship, created = ProductProviderRelationship.objects.get_or_create(
            product=self,
            provider=provider,
            defaults={
                'cost_price': cost_price,
                'lead_time': lead_time,
                'minimum_order_quantity': minimum_order_quantity,
                'is_primary': is_primary
            }
        )
        
        if not created:
            relationship.cost_price = cost_price
            relationship.lead_time = lead_time
            relationship.minimum_order_quantity = minimum_order_quantity
            relationship.is_primary = is_primary
            relationship.save()
        
        return relationship
    
class ProductImage(models.Model):
    """
    Modelo para imágenes adicionales de productos
    """
    product = models.ForeignKey(
        'Product',
        on_delete=models.CASCADE,
        related_name='additional_images',
        verbose_name=_("Producto"),
        help_text=_("Producto al que pertenece la imagen")
    )
    
    image = models.ImageField(
        upload_to='productos/additional/',
        verbose_name=_("Imagen adicional"),
        help_text=_("Imagen adicional del producto")
    )
    
    order = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(3)],
        verbose_name=_("Orden"),
        help_text=_("Orden de la imagen (1-3). La imagen principal es 0.")
    )
    
    caption = models.CharField(
        max_length=255,
        blank=True,
        verbose_name=_("Leyenda"),
        help_text=_("Leyenda o descripción de la imagen")
    )
    
    is_active = models.BooleanField(
        default=True,
        verbose_name=_("Activa"),
        help_text=_("Indica si la imagen está activa y visible")
    )
    
    class Meta:
        verbose_name = _("Imagen de Producto")
        verbose_name_plural = _("Imágenes de Producto")
        ordering = ['order']
        unique_together = ['product', 'order']
    
    def __str__(self):
        return f"Imagen {self.order} - {self.product.name}"
    
    def save(self, *args, **kwargs):
        # Validar que no se exceda el límite de 3 imágenes adicionales
        if self.order > 3:
            raise ValidationError(_("Solo se permiten hasta 3 imágenes adicionales por producto"))
        
        super().save(*args, **kwargs)
