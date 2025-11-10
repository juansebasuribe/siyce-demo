from django.db import migrations, models
from django.conf import settings


class Migration(migrations.Migration):

    dependencies = [
        ('cart', '0003_remove_cart_cart_carts_cart_uu_0e0f8e_idx_and_more'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AlterField(
            model_name='cart',
            name='user',
            field=models.ForeignKey(
                to=settings.AUTH_USER_MODEL,
                on_delete=models.CASCADE,
                related_name='carts',
                null=True,
                blank=True,
                verbose_name='Usuario propietario del carrito',
                help_text='Usuario autenticado propietario del carrito',
            ),
        ),
    ]

