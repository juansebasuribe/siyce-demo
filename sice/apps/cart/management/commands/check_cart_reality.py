from django.core.management.base import BaseCommand
from apps.cart.models import Cart
from django.contrib.auth import get_user_model

User = get_user_model()

class Command(BaseCommand):
    help = 'Verifica la realidad del estado de los carritos'

    def handle(self, *args, **options):
        self.stdout.write("🔍 VERIFICANDO REALIDAD DE CARRITOS")
        
        # Verificar todos los usuarios
        users = User.objects.all()
        
        for user in users:
            self.stdout.write(f"\n👤 Usuario: {user.username}")
            
            # Carritos del usuario
            carts = Cart.objects.filter(user=user).order_by('-creation_date')
            
            active_count = 0
            for cart in carts:
                has_order = hasattr(cart, 'order')
                status = "✅ OK" if not (has_order and cart.is_active) else "❌ PROBLEMA"
                
                self.stdout.write(f"  {status} {cart.cart_uuid} | Activo: {cart.is_active} | Orden: {has_order}")
                
                if cart.is_active:
                    active_count += 1
            
            if active_count > 1:
                self.stdout.write(f"  ⚠️  ADVERTENCIA: {active_count} carritos activos")