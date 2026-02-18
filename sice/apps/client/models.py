import re
from django.db import models
from django.utils.translation import gettext_lazy as _
from django.core.exceptions import ValidationError
from django.core.validators import MinLengthValidator

from apps.base.models import ClientBase
from apps.client.validators import validate_colombian_tax_id


class Client(ClientBase):
    """
    Modelo concreto de cliente. Puede ser persona natural o empresa.
    """

    # --- Persona natural ---
    first_name = models.CharField(
        max_length=100,
        blank=True,
        verbose_name=_("Nombres"),
        help_text=_("Nombres completos (para persona natural)")
    )

    last_name = models.CharField(
        max_length=100,
        blank=True,
        verbose_name=_("Apellidos"),
        help_text=_("Apellidos completos (para persona natural)")
    )

    # --- Empresa ---
    company_name = models.CharField(
        max_length=200,
        blank=True,
        verbose_name=_("Razón social"),
        help_text=_("Nombre de la empresa (para persona jurídica)")
    )

    tax_id = models.CharField(
        max_length=20,
        unique=True,
        blank=True,
        null=True,
        verbose_name=_("NIT / Cédula"),
        help_text=_("Identificación tributaria o documento de identidad"),
        validators=[MinLengthValidator(5), validate_colombian_tax_id]
    )

    # Notas internas
    notes = models.TextField(
        blank=True,
        verbose_name=_("Notas"),
        help_text=_("Observaciones internas sobre el cliente")
    )

    # Metadato para búsqueda por nombre completo (normalizado)
    full_search_name = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
        verbose_name=_("Nombre completo normalizado")
    )

    class Meta:
        verbose_name = _("Cliente")
        verbose_name_plural = _("Clientes")
        ordering = ['-creation_date']
        indexes = [
            models.Index(fields=['tax_id']),
            models.Index(fields=['last_name', 'first_name']),
            models.Index(fields=['company_name']),
            models.Index(fields=['full_search_name']),
        ]

    def __str__(self):
        return self.get_full_name

    @property
    def get_full_name(self):
        """Retorna el nombre completo según el tipo de cliente."""
        if self.client_type == 'individual':
            return f"{self.first_name} {self.last_name}".strip()
        else:  # company
            return self.company_name or self.tax_id or self.email

    def clean(self):
        """Validaciones cruzadas según tipo de cliente."""
        super().clean()
        if self.client_type == 'individual':
            if not self.first_name or not self.last_name:
                raise ValidationError(_("Para persona natural debe ingresar nombres y apellidos."))
            # Limpiar campos de empresa si están llenos por error
            self.company_name = ''
        elif self.client_type == 'company':
            if not self.company_name:
                raise ValidationError(_("Para empresa debe ingresar la razón social."))
            # Limpiar campos de persona natural
            self.first_name = ''
            self.last_name = ''
        else:
            raise ValidationError(_("Tipo de cliente no válido."))

        # Requerir tax_id para facturación (puede ser opcional según reglas)
        if not self.tax_id:
            raise ValidationError(_("El NIT o cédula es obligatorio."))

    # Nota: El método save() ya no necesita asignar full_search_name porque lo hace la señal.
    # Pero mantenemos full_clean() para que las validaciones se ejecuten siempre.
    def save(self, *args, **kwargs):
        if self.tax_id:
            # Elimina puntos y guiones, y guarda solo números
            self.tax_id = re.sub(r'[.\-]', '', self.tax_id)
        super().save(*args, **kwargs)


class Address(models.Model):
    """
    Direcciones del cliente. Un cliente puede tener múltiples direcciones.
    """

    client = models.ForeignKey(
        Client,
        on_delete=models.CASCADE,
        related_name='addresses',
        verbose_name=_("Cliente")
    )

    address_line1 = models.CharField(
        max_length=255,
        verbose_name=_("Dirección línea 1"),
        help_text=_("Calle, número, urbanización")
    )

    address_line2 = models.CharField(
        max_length=255,
        blank=True,
        verbose_name=_("Dirección línea 2"),
        help_text=_("Edificio, piso, oficina")
    )

    city = models.CharField(
        max_length=100,
        verbose_name=_("Ciudad")
    )

    state = models.CharField(
        max_length=100,
        verbose_name=_("Estado / Departamento")
    )

    postal_code = models.CharField(
        max_length=20,
        blank=True,
        verbose_name=_("Código postal")
    )

    country = models.CharField(
        max_length=100,
        default="Colombia",
        verbose_name=_("País")
    )

    is_default = models.BooleanField(
        default=False,
        verbose_name=_("Dirección por defecto"),
        help_text=_("Si está marcada, será la dirección usada por defecto en pedidos")
    )

    address_type = models.CharField(
        max_length=20,
        choices=(
            ('billing', _('Facturación')),
            ('shipping', _('Envío')),
            ('both', _('Ambas')),
        ),
        default='both',
        verbose_name=_("Tipo de dirección")
    )

    class Meta:
        verbose_name = _("Dirección")
        verbose_name_plural = _("Direcciones")
        indexes = [
            models.Index(fields=['client', 'is_default']),
        ]
        ordering = ['-is_default', 'id']

    def __str__(self):
        return f"{self.address_line1}, {self.city}"

    def save(self, *args, **kwargs):
        # Si esta dirección es la predeterminada, quitar el flag de las otras
        if self.is_default:
            Address.objects.filter(client=self.client, is_default=True).exclude(pk=self.pk).update(is_default=False)
        super().save(*args, **kwargs)