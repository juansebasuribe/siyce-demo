from django.db.models import TextChoices
from django.utils.translation import gettext_lazy as _

class Roles(TextChoices):
    
        OPERATOR = 'operator', _('Operario'),
        EDITOR = 'editor', _('Editor'),
        SUPERVISOR = 'supervisor', ('Supervisor'),
        MANAGER = 'manager', _('Gerente'),
        SELLER = 'seller', _('Vendedor'),
        SELLER_TT = 'seller_tt', _('Vendedor T&T')
        SELLER_EXECUTIVE = 'seller_executive', _('Vendedor Ejecutivo')