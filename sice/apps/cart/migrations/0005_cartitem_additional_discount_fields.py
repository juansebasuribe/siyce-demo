from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import migrations, models


def set_default_discount_fields(apps, schema_editor):
    CartItem = apps.get_model('cart', 'CartItem')
    for item in CartItem.objects.all():
        base_price = item.unit_price or Decimal('0.00')
        CartItem.objects.filter(pk=item.pk).update(
            base_unit_price=base_price,
            additional_discount_percent=Decimal('0.00'),
            additional_discount_amount=Decimal('0.00'),
        )


class Migration(migrations.Migration):

    dependencies = [
        ('cart', '0004_alter_cart_user_to_fk'),
    ]

    operations = [
        migrations.AddField(
            model_name='cartitem',
            name='base_unit_price',
            field=models.DecimalField(
                decimal_places=2,
                default=Decimal('0.00'),
                help_text='Precio unitario antes de aplicar descuentos manuales',
                max_digits=10,
                validators=[MinValueValidator(Decimal('0.00'))],
                verbose_name='Precio base',
            ),
        ),
        migrations.AddField(
            model_name='cartitem',
            name='additional_discount_percent',
            field=models.DecimalField(
                decimal_places=2,
                default=Decimal('0.00'),
                help_text='Descuento adicional aplicado por el vendedor (0-20%)',
                max_digits=5,
                validators=[
                    MinValueValidator(Decimal('0.00')),
                    MaxValueValidator(Decimal('20.00')),
                ],
                verbose_name='Descuento adicional (%)',
            ),
        ),
        migrations.AddField(
            model_name='cartitem',
            name='additional_discount_amount',
            field=models.DecimalField(
                decimal_places=2,
                default=Decimal('0.00'),
                help_text='Valor descontado por unidad producto',
                max_digits=10,
                validators=[MinValueValidator(Decimal('0.00'))],
                verbose_name='Valor descuento adicional',
            ),
        ),
        migrations.RunPython(set_default_discount_fields, migrations.RunPython.noop),
    ]
