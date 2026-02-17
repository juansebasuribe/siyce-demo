from rest_framework import serializers
from django.utils.timezone import now

from apps.order.models import Order, OrderItem, OrderHistory
from apps.order.services.services import OrderValidationService
from apps.order.types import OrderStatus
from apps.product.serializers import ProductSimpleSerializer
from apps.warehouse.serializers import LocationSimpleSerializer
from apps.user.serializers import CustomUserSerializer
from apps.order.types import OrderStatus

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
    client_identifier = serializers.CharField(write_only=True)
    payment_type = serializers.ChoiceField(choices=OrderStatus.choices, default='cash')

    class Meta:
        model = Order
        fields = ['cart_uuid', 'shipping_address', 'notes', 'client_identifier', 'payment_type']

    def validate_client_identifier(self, value):
        from apps.client.models import Client
        try:
            if value.isdigit():
                client = Client.objects.get(pk=int(value))
            else:
                client = Client.objects.get(tax_id=value)
        except Client.DoesNotExist:
            raise serializers.ValidationError("Cliente no encontrado.")
        if not client.is_active:
            raise serializers.ValidationError("Cliente inactivo.")
        return client

    def validate(self, data):
        client = data.get('client_identifier')
        cart_uuid = data.get('cart_uuid')
        from apps.cart.models import Cart
        try:
            cart = Cart.objects.get(cart_uuid=cart_uuid, user=self.context['request'].user)
        except Cart.DoesNotExist:
            raise serializers.ValidationError({"cart_uuid": "Carrito no válido"})

        if data.get('payment_type') == 'credit':
            can, msg = client.can_make_order(cart.total_price)
            if not can:
                raise serializers.ValidationError(msg)
        return data

    def create(self, validated_data):
        client = validated_data.pop('client_identifier')
        cart_uuid = validated_data.pop('cart_uuid')
        payment_type = validated_data.pop('payment_type', 'cash')
        from apps.cart.models import Cart
        cart = Cart.objects.get(cart_uuid=cart_uuid, user=self.context['request'].user)
        from apps.order.services.services import OrderService
        order_service = OrderService()
        order = order_service.create_order(
            cart=cart,
            seller=self.context['request'].user,
            shipping_address=validated_data.get('shipping_address'),
            client=client,
            payment_type=payment_type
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
    
class AccountReceivableOrderSerializer(serializers.ModelSerializer):
    client_name = serializers.CharField(source='client.get_full_name')
    client_tax_id = serializers.CharField(source='client.tax_id')
    days_overdue = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            'order_uuid', 'client_name', 'client_tax_id', 'total_amount',
            'order_date', 'due_date', 'days_overdue', 'is_paid', 'payment_type'
        ]

    def get_days_overdue(self, obj):
        if obj.due_date and not obj.is_paid:
            return (now().date() - obj.due_date).days
        return 0
    
    