from django.db.models import TextChoices
from django.utils.translation import gettext_lazy as _


class LocationType(TextChoices):
    WAREHOUSE = 'warehouse', _('Almacén')
    STORAGE = 'storage', _('Bodega')
    STORE = 'store', _('Tienda')
    SHOWROOM = 'showroom', _('Sala de Exhibición')
