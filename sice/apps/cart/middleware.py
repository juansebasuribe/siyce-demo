# apps/cart/middleware.py
from apps.cart.services import CartService

class CartMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Solo procesar si el usuario está autenticado y es seller
        if request.user.is_authenticated and hasattr(request.user, 'role'):
            if request.user.role in ['seller', 'seller_tt', 'seller_executive']:
                # Asegurar que el usuario tenga un carrito activo
                cart_service = CartService()
                cart_service.ensure_user_has_active_cart(request.user)
        
        response = self.get_response(request)
        return response