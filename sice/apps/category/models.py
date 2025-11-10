from django.db import models
from django.utils.translation import gettext_lazy as _
from apps.base.models import BaseModel 

class Category(BaseModel):
    """
    Modelo para categorizar los productos del inventario.
    Soporta una estructura jerárquica con parent-child.
    """
    
    name = models.CharField(
        max_length=100,
        unique=True,
        verbose_name=_("Nombre de categoría"),
        help_text=_("Nombre descriptivo de la categoría")
    )
    
    description = models.TextField(
        blank=True,
        verbose_name=_("Descripción"),
        help_text=_("Descripción detallada de la categoría")
    )
    
    # Para crear categorías jerárquicas (opcional)
    parent = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='subcategories',
        verbose_name=_("Categoría padre"),
        help_text=_("Categoría superior en la jerarquía")
    )
    
    # Para ordenamiento personalizado
    order = models.PositiveIntegerField(
        default=0,
        verbose_name=_("Orden"),
        help_text=_("Número para ordenar las categorías")
    )
    
    # Imagen representativa de la categoría
    image = models.ImageField(
        upload_to='categorias/',
        null=True,
        blank=True,
        verbose_name=_("Imagen"),
        help_text=_("Imagen representativa de la categoría")
    )
    
    class Meta:
        verbose_name = _("Categoría")
        verbose_name_plural = _("Categorías")
        ordering = ['order', 'name']
        indexes = [
            models.Index(fields=['name']),
            models.Index(fields=['parent', 'active']),
        ]
    
    def __str__(self):
        return self.name
    
    @property
    def is_category_root(self):
        """Verifica si la categoría es raíz (no tiene padre)"""
        return self.parent is None
    
    @property
    def level(self):
        """Calcula el nivel en la jerarquía de categorías"""
        if self.parent is None:
            return 0
        return self.parent.level + 1
    
    def get_tree(self):
        """Obtiene todas las subcategorías en forma de árbol"""
        categories = []
        for subcategory in self.subcategories.filter(active=True):
            categories.append(subcategory)
            categories.extend(subcategory.get_tree())
        return categories
