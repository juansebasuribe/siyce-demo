from django.db.models.signals import pre_save, post_save
from django.dispatch import receiver
from apps.client.models import Client, Address


@receiver(pre_save, sender=Client)
def set_full_search_name(sender, instance, **kwargs):
    """
    Actualiza el campo de búsqueda normalizado antes de guardar.
    Esto evita tener que llamar manualmente a instance.full_clean() o asignarlo en save().
    """
    instance.full_search_name = instance.get_full_name.upper()


@receiver(post_save, sender=Client)
def ensure_default_address(sender, instance, created, **kwargs):
    """
    Ejemplo: cuando se crea un cliente y no tiene ninguna dirección,
    se podría crear una dirección vacía o por defecto.
    Por ahora solo es un placeholder, se puede implementar si es necesario.
    """
    if created and not instance.addresses.exists():
        # Opcional: crear dirección por defecto con datos mínimos
        # Address.objects.create(client=instance, address_line1="Por definir", city="", state="", country="Colombia")
        pass