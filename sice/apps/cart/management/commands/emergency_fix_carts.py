from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.cart.models import Cart
from apps.order.models import Order

class Command(BaseCommand):
    help = 'REPARACIÓN DE EMERGENCIA: Cierra todos los carritos con órdenes'

    def handle(self, *args, **options):
        self.stdout.write("🚨 INICIANDO REPARACIÓN DE EMERGENCIA")
        
        # 1. Encontrar todos los carritos con órdenes
        carts_with_orders = Cart.objects.filter(order__isnull=False)
        self.stdout.write(f"🔍 Encontrados {carts_with_orders.count()} carritos con órdenes")
        
        # 2. Cerrar los que estén activos
        active_with_orders = carts_with_orders.filter(is_active=True)
        self.stdout.write(f"🚨 {active_with_orders.count()} carritos con órdenes están ACTIVOS (ERROR)")
        
        fixed_count = 0
        for cart in active_with_orders:
            self.stdout.write(f"🔒 CERRANDO: {cart.cart_uuid} (Orden: {cart.order.order_uuid})")
            cart.is_active = False
            cart.closed_at = timezone.now()
            cart.save()
            fixed_count += 1
        
        # 3. Verificar estado final
        still_active = Cart.objects.filter(order__isnull=False, is_active=True).count()
        
        if still_active == 0:
            self.stdout.write(self.style.SUCCESS(f'✅ REPARACIÓN EXITOSA: Se cerraron {fixed_count} carritos'))
        else:
            self.stdout.write(self.style.ERROR(f'❌ ERROR: Aún hay {still_active} carritos con órdenes activos'))