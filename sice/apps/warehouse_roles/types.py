from django.db.models import TextChoices
from django.utils.translation import gettext_lazy as _

class RoleTypesWarehouse(TextChoices):
    
        EDITOR = 'editor', _('Editor'),
        OPERATOR = 'operator', _('Operario'),
        MANAGER = 'manager', _('Gerente'),
        WAREHOUSE_SELLER = 'warehouse_seller', _('Vendedor Almacen')