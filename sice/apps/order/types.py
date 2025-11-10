from django.db.models import TextChoices
from django.utils.translation import gettext_lazy as _
    
class OrderStatus(TextChoices):
    """Estados del ciclo de vida de una orden"""
    PENDING = 'PENDING', _('Pendiente')
    CONFIRMED = 'CONFIRMED', _('Confirmada')
    PROCESSING = 'PROCESSING', _('Procesando')
    SHIPPED = 'SHIPPED', _('Enviada')
    DELIVERED = 'DELIVERED', _('Entregada')
    CANCELLED = 'CANCELLED', _('Cancelada')
    REFUNDED = 'REFUNDED', _('Reembolsada')