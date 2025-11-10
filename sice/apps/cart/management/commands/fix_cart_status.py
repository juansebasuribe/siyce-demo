from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.cart.models import Cart
from apps.order.models import Order

class Command(BaseCommand):
    help = 'Cierra carritos que tienen órdenes pero siguen activos'

    def handle(self, *args, **options):
        # Buscar carritos que tienen órdenes pero están activos
        carts_with_orders = Cart.objects.filter(
            order__isnull=False,  # Tiene orden
            is_active=True        # Pero está activo
        )
        
        self.stdout.write(f"🔍 Encontrados {carts_with_orders.count()} carritos con órdenes pero activos")
        
        for cart in carts_with_orders:
            self.stdout.write(f"🔒 Cerrando carrito: {cart.cart_uuid} (Orden: {cart.order.order_uuid})")
            cart.is_active = False
            cart.closed_at = timezone.now()
            cart.save()
        
        self.stdout.write(self.style.SUCCESS('✅ Todos los carritos corregidos'))