from django.core.management.base import BaseCommand
from django.db import transaction
from apps.order.models import Order
from apps.cart.models import Cart
from collections import defaultdict

class Command(BaseCommand):
    help = 'Limpia órdenes duplicadas por carrito'

    def handle(self, *args, **options):
        with transaction.atomic():
            # Encontrar carritos con múltiples órdenes
            cart_orders = defaultdict(list)
            
            for order in Order.objects.all():
                cart_orders[order.cart_id].append(order)
            
            deleted_count = 0
            
            for cart_id, orders in cart_orders.items():
                if len(orders) > 1:
                    self.stdout.write(f"Carrito {cart_id} tiene {len(orders)} órdenes")
                    
                    # Mantener la orden más reciente, eliminar las demás
                    orders_sorted = sorted(orders, key=lambda x: x.creation_date, reverse=True)
                    
                    for order in orders_sorted[1:]:
                        self.stdout.write(f"  Eliminando orden duplicada: {order.order_uuid}")
                        order.delete()
                        deleted_count += 1
            
            self.stdout.write(
                self.style.SUCCESS(f'Se eliminaron {deleted_count} órdenes duplicadas')
            )