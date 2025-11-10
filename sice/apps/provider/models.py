from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.base.models import BaseModel

class Provider(BaseModel):
    """
    Modelo para gestionar proveedores de productos.
    """
    
    IDENTIFICATION_TYPES = [
        ('nit', 'NIT'),
        ('cc', 'Cédula de Ciudadanía'),
        ('ce', 'Cédula de Extranjería'),
        ('pasaporte', 'Pasaporte'),
        ('otros', 'Otros'),
    ]
    
    name = models.CharField(
        max_length=200,
        verbose_name=_("Nombre o Razón Social"),
        help_text=_("Nombre completo o razón social del proveedor")
    )
    
    identification_type = models.CharField(
        max_length=20,
        choices=IDENTIFICATION_TYPES,
        default='nit',
        verbose_name=_("Tipo de Identificación")
    )
    
    identification_number = models.CharField(
        max_length=20,
        unique=True,
        verbose_name=_("Número de Identificación"),
        help_text=_("NIT, cédula, u otro número de identificación")
    )
    
    address = models.TextField(
        blank=True,
        verbose_name=_("Dirección"),
        help_text=_("Dirección completa del proveedor")
    )
    
    phone_number = models.CharField(
        max_length=20,
        blank=True,
        verbose_name=_("Teléfono"),
        help_text=_("Número de teléfono de contacto")
    )
    
    email = models.EmailField(
        blank=True,
        verbose_name=_("Correo Electrónico"),
        help_text=_("Correo electrónico de contacto")
    )
    
    contact = models.CharField(
        max_length=100,
        blank=True,
        verbose_name=_("Persona de Contacto"),
        help_text=_("Nombre de la persona de contacto directo")
    )
    
    # Información bancaria opcional
    bank = models.CharField(
        max_length=100,
        blank=True,
        verbose_name=_("Banco"),
        help_text=_("Nombre del banco para transferencias")
    )
    
    account_type = models.CharField(
        max_length=20,
        blank=True,
        choices=[('ahorros', 'Ahorros'), ('corriente', 'Corriente')],
        verbose_name=_("Tipo de Cuenta")
    )
    
    account_number = models.CharField(
        max_length=50,
        blank=True,
        verbose_name=_("Número de Cuenta"),
        help_text=_("Número de cuenta bancaria")
    )
    
    # Calificación del proveedor
    rating = models.PositiveSmallIntegerField(
        default=0,
        verbose_name=_("Calificación"),
        help_text=_("Calificación del 1 al 5 basada en experiencias previas"),
        validators=[MaxValueValidator(5)]
    )
    
    comments = models.TextField(
        blank=True,
        verbose_name=_("Observaciones"),
        help_text=_("Notas adicionales sobre el proveedor")
    )
    
    class Meta:
        verbose_name = _("Proveedor")
        verbose_name_plural = _("Proveedores")
        ordering = ['name']
        indexes = [
            models.Index(fields=['name']),
            models.Index(fields=['identification_number']),
            models.Index(fields=['active']),
        ]
        unique_together = ['identification_type', 'identification_number']
    
    def __str__(self):
        return f"{self.name} ({self.identification_number})"
    
    @property
    def contact_information(self):
        """Devuelve la información de contacto formateada"""
        contact_info = []
        if self.phone_number:
            contact_info.append(f"Tel: {self.phone_number}")
        if self.email:
            contact_info.append(f"Email: {self.email}")
        if self.contact:
            contact_info.append(f"Contacto: {self.contact}")
        return " | ".join(contact_info)
    
    @property
    def banking_information(self):
        """Devuelve la información bancaria formateada"""
        if not all([self.bank, self.account_type, self.account_number]):
            return "Información bancaria incompleta"
        
        return f"{self.bank} - {self.account_type} - {self.account_number}"
        
    def update_rating(self, new_rating):
        """
        Actualiza la calificación del proveedor con validación.
        Podría implementarse lógica más compleja con promedio histórico.
        """
        if not (1 <= new_rating <= 5):
            raise ValidationError("La calificación debe estar entre 1 y 5")
        
        self.rating = new_rating
        self.save()
