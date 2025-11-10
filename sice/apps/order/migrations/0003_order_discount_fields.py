from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import migrations, models


def seed_order_item_pricing(apps, schema_editor):
    OrderItem = apps.get_model('order', 'OrderItem')
    for item in OrderItem.objects.all():
        base_price = item.unit_price or Decimal('0.00')
        OrderItem.objects.filter(pk=item.pk).update(
            base_unit_price=base_price,
            additional_discount_percent=Decimal('0.00'),
            additional_discount_amount=Decimal('0.00'),
        )


class Migration(migrations.Migration):

    dependencies = [
        ('order', '0002_order_shipping_address'),
    ]

    operations = [
        migrations.AddField(
            model_name='order',
            name='total_discount',
            field=models.DecimalField(
                decimal_places=2,
                default=Decimal('0.00'),
                max_digits=12,
                validators=[MinValueValidator(Decimal('0.00'))],
            ),
        ),
        migrations.AddField(
            model_name='orderitem',
            name='base_unit_price',
            field=models.DecimalField(
                decimal_places=2,
                default=Decimal('0.00'),
                help_text='Precio unitario antes de descuentos manuales',
                max_digits=10,
                validators=[MinValueValidator(Decimal('0.00'))],
                verbose_name='Precio base',
            ),
        ),
        migrations.AddField(
            model_name='orderitem',
            name='additional_discount_percent',
            field=models.DecimalField(
                decimal_places=2,
                default=Decimal('0.00'),
                help_text='Descuento adicional aplicado al crear la orden',
                max_digits=5,
                validators=[
                    MinValueValidator(Decimal('0.00')),
                    MaxValueValidator(Decimal('20.00')),
                ],
                verbose_name='Descuento adicional (%)',
            ),
        ),
        migrations.AddField(
            model_name='orderitem',
            name='additional_discount_amount',
            field=models.DecimalField(
                decimal_places=2,
                default=Decimal('0.00'),
                help_text='Valor descontado por unidad en la orden',
                max_digits=10,
                validators=[MinValueValidator(Decimal('0.00'))],
                verbose_name='Valor descuento adicional',
            ),
        ),
        migrations.RunPython(seed_order_item_pricing, migrations.RunPython.noop),
    ]
