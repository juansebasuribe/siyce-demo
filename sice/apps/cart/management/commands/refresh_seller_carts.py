# management/commands/refresh_seller_carts.py
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from apps.cart.login_cart_handler import LoginCartHandler

User = get_user_model()

class Command(BaseCommand):
    help = 'Crea carritos NUEVOS para usuarios sellers'

    def handle(self, *args, **options):
        users = User.objects.all()
        self.stdout.write(f"🔄 Procesando {users.count()} usuarios...")
        
        new_carts = 0
        for user in users:
            if LoginCartHandler.should_create_cart(user):
                cart = LoginCartHandler.create_fresh_cart(user)
                self.stdout.write(f"✅ {user.username}: {cart.cart_uuid}")
                new_carts += 1
            else:
                self.stdout.write(f"⏭️ {user.username}: No es seller")
        
        self.stdout.write(self.style.SUCCESS(f'🎯 Creados {new_carts} carritos nuevos'))