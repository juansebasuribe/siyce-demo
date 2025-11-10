from django.db.models import TextChoices
from django.utils.translation import gettext_lazy as _

class MovementType(TextChoices):
    ENTRY = 'entry', _('Entrada')
    EXIT = 'exit', _('Salida')
    ADJUSTMENT = 'adjustment', _('Ajuste')
    TRANSFER = 'transfer', _('Transferencia')
    RETURN = 'return', _('Devolución')
    
    
class ReturnReason(TextChoices):
    DAMAGED = 'damaged', _('Producto dañado')
    WRONG_ITEM = 'wrong_item', _('Producto incorrecto')
    EXPIRED = 'expired', _('Producto vencido')
    QUALITY_ISSUE = 'quality_issue', _('Problema de calidad')
    OTHER = 'other', _('Otro')