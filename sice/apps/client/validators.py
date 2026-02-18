import re
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

def validate_colombian_tax_id(value):
    """
    Validador simple para NIT o cédula colombiana.
    Formato NIT: 123.456.789-0 (3 dígitos + punto + 3 dígitos + punto + 3 dígitos + guión + dígito)
    Cédula: 1-10 dígitos.
    """
    if not value:
        return
    # Remover espacios
    value = value.strip()
    # Formato NIT con puntos: 9 dígitos agrupados, guión, 1 dígito
    nit_pattern = r'^\d{3}\.\d{3}\.\d{3}-\d$'
    cedula_pattern = r'^\d{1,10}$'
    if not (re.match(nit_pattern, value) or re.match(cedula_pattern, value)):
        raise ValidationError(
            _("El NIT debe tener formato 123.456.789-0 o la cédula solo números (hasta 10 dígitos).")
        )