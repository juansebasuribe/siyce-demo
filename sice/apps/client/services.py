from decimal import Decimal
from django.db.models import Sum
from django.utils.translation import gettext_lazy as _


class ClientService:
    """
    Servicios relacionados con clientes.
    """

    @staticmethod
    def calculate_average_order(client):
        from apps.order.models import Order
        orders = Order.objects.filter(
            seller=client,
            status='completed'  # ← Correcto, no usa 'paid'
        )
        total = orders.aggregate(total=Sum('total_amount'))['total']
        count = orders.count()
        return total / count if count > 0 else Decimal('0.00')

    @staticmethod
    def suggest_credit_limit(client):
        """
        Sugiere un límite de crédito basado en historial de compras.
        """
        avg = ClientService.calculate_average_order(client)
        # Regla: límite sugerido = 3 * promedio
        return avg * 3

    @staticmethod
    def get_client_summary(client):
        """
        Devuelve un resumen del cliente para reportes.
        """
        return {
            'id': client.id,
            'full_name': client.get_full_name,
            'email': client.email,
            'phone': client.phone,
            'total_debt': client.total_debt,
            'credit_limit': client.credit_limit,
            'available_credit': client.available_credit,
            'total_orders': client.orders.count() if hasattr(client, 'orders') else 0,
        }

    @staticmethod
    def can_modify_client(user):
        """
        Permisos para modificar clientes (similar a precios).
        """
        if not user or not hasattr(user, 'profile'):
            return False
        profile = user.profile
        return profile.is_administrator or profile.is_supervisor or profile.is_editor