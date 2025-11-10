# management/commands/fix_all_user_carts.py
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from apps.cart.services import CartService

User = get_user_model()

class Command(BaseCommand):
    help = 'Garantiza que todos los usuarios sellers tengan carritos activos'

    def handle(self, *args, **options):
        cart_service = CartService()
        
        # Obtener todos los usuarios
        all_users = User.objects.all()
        
        self.stdout.write(f"🔧 Procesando {all_users.count()} usuarios...")
        
        fixed_count = 0
        skipped_count = 0
        
        for user in all_users:
            try:
                cart = cart_service.ensure_user_has_active_cart(user)
                
                if cart:
                    self.stdout.write(
                        f"✅ {user.username}: {cart.cart_uuid} (Activo: {cart.is_active})"
                    )
                    fixed_count += 1
                else:
                    self.stdout.write(
                        f"⏭️ {user.username}: No requiere carrito"
                    )
                    skipped_count += 1
                    
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f"❌ {user.username}: {str(e)}")
                )
        
        self.stdout.write(
            self.style.SUCCESS(f'🎯 Se arreglaron {fixed_count} carritos, se omitieron {skipped_count} usuarios')
        )