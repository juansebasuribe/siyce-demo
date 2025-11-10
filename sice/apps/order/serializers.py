from rest_framework import serializers

from apps.order.models import Order, OrderItem, OrderHistory
from apps.order.services.services import OrderValidationService
from apps.order.types import OrderStatus
from apps.product.serializers import ProductSimpleSerializer
from apps.warehouse.serializers import LocationSimpleSerializer
from apps.user.serializers import CustomUserSerializer

class OrderItemSerializer(serializers.ModelSerializer):
    """Serializer para items de orden"""
    product = ProductSimpleSerializer(read_only=True)
    total_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = OrderItem
        fields = [
            'id', 'product', 'quantity', 'unit_price', 'total_price',
            'product_name', 'product_bar_code'
        ]
        read_only_fields = ['id', 'product_name', 'product_bar_code']

class OrderHistorySerializer(serializers.ModelSerializer):
    """Serializer para el historial de órdenes"""
    old_status_display = serializers.CharField(source='get_old_status_display', read_only=True)
    new_status_display = serializers.CharField(source='get_new_status_display', read_only=True)

    class Meta:
        model = OrderHistory
        fields = [
            'id', 'old_status', 'old_status_display', 'new_status', 'new_status_display',
            'notes', 'creation_date'
        ]
        read_only_fields = fields

class OrderSerializer(serializers.ModelSerializer):
    """Serializer base para Order"""
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    seller = CustomUserSerializer(read_only=True)
    location = LocationSimpleSerializer(read_only=True)

    class Meta:
        model = Order
        fields = [
            'order_uuid', 'status', 'status_display', 'seller', 'location',
            'total_items', 'total_price', 'subtotal', 'tax_amount', 'total_amount',
            'shipping_address', 'order_date', 'processed_date', 'shipped_date',
            'delivered_date', 'tracking_number', 'notes'
        ]
        read_only_fields = [
            'order_uuid', 'order_date', 'processed_date', 'shipped_date', 'delivered_date'
        ]

class OrderCreateSerializer(serializers.ModelSerializer):
    cart_uuid = serializers.UUIDField(write_only=True)

    class Meta:
        model = Order
        fields = ['cart_uuid', 'shipping_address', 'notes']  # ✅ Incluir notes si existe

    def validate_cart_uuid(self, value):
        """Valida que el carrito exista y pertenezca al usuario"""
        from apps.cart.models import Cart
        request = self.context.get('request')
        try:
            cart = Cart.objects.get(cart_uuid=value, user=request.user)
        except Cart.DoesNotExist:
            raise serializers.ValidationError("Carrito no encontrado o no pertenece al usuario.")
        
        # Verificar que el carrito no tenga ya una orden
        if hasattr(cart, 'order'):
            raise serializers.ValidationError("Este carrito ya tiene una orden asociada.")
        
        return value

    def create(self, validated_data):
        from apps.order.services.services import OrderService
        from apps.cart.models import Cart

        cart_uuid = validated_data.pop('cart_uuid')
        shipping_address = validated_data.get('shipping_address')
        request = self.context.get('request')

        # Obtener el carrito
        cart = Cart.objects.get(cart_uuid=cart_uuid)

        # ✅ USAR EL SERVICIO CORREGIDO (sin pasar location)
        order_service = OrderService()
        order = order_service.create_order(
            cart=cart,
            seller=request.user,
            shipping_address=shipping_address
        )

        return order

class OrderDetailSerializer(OrderSerializer):
    """Serializer para detalle de orden que incluye items e historial"""
    items = OrderItemSerializer(many=True, read_only=True)
    history = OrderHistorySerializer(many=True, read_only=True)

    class Meta(OrderSerializer.Meta):
        fields = OrderSerializer.Meta.fields + ['items', 'history']

class OrderStatusUpdateSerializer(serializers.Serializer):
    """Serializer para actualizar el estado de una orden"""
    status = serializers.ChoiceField(choices=OrderStatus.choices)
    notes = serializers.CharField(required=False, allow_blank=True)

    def validate_status(self, value):
        """Valida la transición de estado"""
        order = self.context.get('order')
        if not OrderValidationService.validate_order_transition(order.status, value):
            raise serializers.ValidationError(
                f"No se puede cambiar el estado de {order.status} a {value}"
            )
        return value
    
