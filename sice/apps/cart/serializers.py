from rest_framework import serializers

from apps.order.models import Order
from apps.cart.models import Cart
from apps.cart.models import CartItem
from apps.cart.utils import calculate_price_by_role
from apps.product.serializers import ProductSimpleSerializer
from apps.user.serializers import CustomUserSerializer
from apps.order.types import OrderPayment

class CartItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.name', read_only=True)
    product_bar_code = serializers.CharField(source='product.bar_code', read_only=True)
    line_subtotal = serializers.SerializerMethodField()
    line_discount = serializers.SerializerMethodField()
    line_total = serializers.SerializerMethodField()
    total_price = serializers.SerializerMethodField(method_name='get_total_price_value')
    current_price = serializers.SerializerMethodField()

    

    class Meta:
        model = CartItem
        fields = [
            'id', 'product', 'product_name', 'product_bar_code',
            'quantity', 'base_unit_price', 'unit_price',
            'additional_discount_percent', 'additional_discount_amount',
            'line_subtotal', 'line_discount', 'line_total',
            'total_price', 'get_total_price', 'current_price'
        ]

        read_only_fields = [
            'product', 'base_unit_price', 'unit_price',
            'additional_discount_percent', 'additional_discount_amount',
            'line_subtotal', 'line_discount', 'line_total',
            'total_price', 'get_total_price', 'current_price'
        ]

    

    def validate_quantity(self, value):
        """Validar que la cantidad sea positiva"""
        if value <= 0:

            raise serializers.ValidationError("La cantidad debe ser mayor a 0")

        return value

    

    def get_line_subtotal(self, obj):
        """Subtotal por ítem antes del descuento adicional"""
        return obj.base_unit_price * obj.quantity

    

    def get_line_discount(self, obj):
        """Descuento total aplicado al ítem"""
        return obj.additional_discount_amount * obj.quantity

    

    def get_line_total(self, obj):
        """Total del ítem después del descuento manual"""
        return obj.unit_price * obj.quantity

    

    def get_total_price_value(self, obj):
        """Compatibilidad con el frontend"""
        return obj.get_total_price()

    def get_current_price(self, obj):
        """Precio que aplica según el rol del usuario"""
        request = self.context.get('request')
        user = request.user if request else None
        return calculate_price_by_role(obj.product, user)

class CartItemCreateSerializer(serializers.ModelSerializer):
    """Serializer específico para crear items del carrito"""
    product_id = serializers.IntegerField(required=False, write_only=True)
    bar_code = serializers.CharField(required=False, write_only=True, max_length=100)
    
    class Meta:
        model = CartItem
        fields = ['product_id', 'bar_code', 'quantity']
    
    def validate(self, data):
        """Validar que se proporcione product_id O bar_code, pero no ambos"""
        product_id = data.get('product_id')
        bar_code = data.get('bar_code')
        
        if not product_id and not bar_code:
            raise serializers.ValidationError(
                "Se debe proporcionar product_id o bar_code"
            )
        
        if product_id and bar_code:
            raise serializers.ValidationError(
                "Solo se debe proporcionar product_id o bar_code, no ambos"
            )
        
        return data
    
    def validate_product_id(self, value):
        """Validar que el producto exista, esté activo y tenga retail_price"""
        from apps.product.models import Product
        try:
            product = Product.objects.get(id=value, active=True)
            # Verificar que el producto tenga retail_price
            if not hasattr(product, 'retail_price') or product.retail_price is None:
                raise serializers.ValidationError("El producto no tiene un precio de venta asignado")
            return value
        except Product.DoesNotExist:
            raise serializers.ValidationError("Producto no encontrado o inactivo")
    
    def validate_bar_code(self, value):
        """Validar que el producto con código de barras exista, esté activo y tenga retail_price"""
        from apps.product.models import Product
        try:
            product = Product.objects.get(bar_code=value, active=True)
            # Verificar que el producto tenga retail_price
            if not hasattr(product, 'retail_price') or product.retail_price is None:
                raise serializers.ValidationError("El producto no tiene un precio de venta asignado")
            return value
        except Product.DoesNotExist:
            raise serializers.ValidationError(
                "Producto con código de barras no encontrado o inactivo"
            )
    
    def create(self, validated_data):
        """Crear el cart item usando product_id o bar_code"""
        from apps.product.models import Product
        
        product_id = validated_data.pop('product_id', None)
        bar_code = validated_data.pop('bar_code', None)
        quantity = validated_data.get('quantity', 1)
        
        cart = self.context['cart']
        
        # Obtener el producto por ID o código de barras
        if product_id:
            product = Product.objects.get(id=product_id, active=True)
        elif bar_code:
            product = Product.objects.get(bar_code=bar_code, active=True)
        else:
            raise serializers.ValidationError("Se requiere product_id o bar_code")
        
        # Verificar una vez más que tenga retail_price
        if not hasattr(product, 'retail_price') or product.retail_price is None:
            raise serializers.ValidationError("El producto no tiene un precio de venta asignado")
        
        # Usar el método add_item del carrito
        cart_item = cart.add_item(product, quantity)
        return cart_item

class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    user_details = CustomUserSerializer(source='user', read_only=True)
    items_count = serializers.IntegerField(read_only=True)
    is_expired = serializers.BooleanField(read_only=True)
    subtotal = serializers.SerializerMethodField()

    total_discount = serializers.SerializerMethodField()

    total_amount = serializers.SerializerMethodField()

    currency = serializers.SerializerMethodField()

    

    
    class Meta:
        model = Cart
        fields = [
            'id', 'cart_uuid', 'user', 'user_details', 'session_key',
            'total_items', 'total_price', 'is_active', 'expires_at',
            'is_expired', 'items_count', 'items', 'notes',
            'subtotal', 'total_discount', 'total_amount', 'currency',

            'creation_date', 'update_date'
        ]
        read_only_fields = [
            'id', 'cart_uuid', 'user', 'user_details', 'session_key',
            'total_items', 'total_price', 'is_active', 'expires_at',
            'subtotal', 'total_discount', 'total_amount', 'currency',

            'is_expired', 'items_count', 'items', 'creation_date', 'update_date'
        ]
    
    def to_representation(self, instance):
        """
        Personalizar la representación para usar cart_uuid como identificador principal
        """
        representation = super().to_representation(instance)
        
        # Mover cart_uuid al inicio y hacerlo el identificador principal
        cart_uuid = representation.pop('cart_uuid')
        new_representation = {'cart_uuid': cart_uuid}
        
        # Agregar el resto de los campos
        for key, value in representation.items():
            new_representation[key] = value
        
        return new_representation

class CartCloseCreateOrderSerializer(serializers.Serializer):
    """
    Serializer para cerrar carrito y crear orden
    ACTUALIZADO: Incluye location_id requerido
    """
    shipping_address = serializers.CharField(
        required=True,
        max_length=500,
        help_text="Dirección de envío para la orden"
    )
    
    location_id = serializers.IntegerField(
        required=True,
        help_text="ID de la ubicación/warehouse desde donde se crea la orden"
    )
    
    client_identifier = serializers.CharField(
        required=True, 
        help_text="ID o NIT del cliente"
    )
    
    payment_type = serializers.ChoiceField(
        choices=OrderPayment.choices,
        default='cash',
        required=False
    )
    
    notes = serializers.CharField(required=False, allow_blank=True, max_length=500)
    
    def validate_location_id(self, value):
        """
        Validar que el location_id existe y está activo
        """
        from apps.warehouse.models import Location
        try:
            location = Location.objects.get(id=value, is_active=True)
            return value
        except Location.DoesNotExist:
            raise serializers.ValidationError("La ubicación especificada no existe o no está activa")
        
    def validate_client_identifier(self, value):
        from apps.client.models import Client
        try:
            if value.isdigit():
                client = Client.objects.get(pk=int(value))
            else:
                client = Client.objects.get(tax_id=value)
            if not client.is_active:
                raise serializers.ValidationError("El cliente está inactivo")
            return client  # Devuelve el objeto cliente directamente
        except Client.DoesNotExist:
            raise serializers.ValidationError("Cliente no encontrado")

class CartDetailSerializer(serializers.ModelSerializer):

    """Serializer detallado para el carrito con información extendida"""
    items = CartItemSerializer(many=True, read_only=True)
    user_details = CustomUserSerializer(source='user', read_only=True)
    items_count = serializers.IntegerField(read_only=True)
    is_expired = serializers.BooleanField(read_only=True)
    subtotal = serializers.SerializerMethodField()
    total_discount = serializers.SerializerMethodField()
    total_amount = serializers.SerializerMethodField()
    currency = serializers.SerializerMethodField()



    class Meta:
        model = Cart
        fields = [
            'id', 'cart_uuid', 'user', 'user_details', 'session_key',
            'total_items', 'total_price', 'is_active', 'expires_at',
            'is_expired', 'items_count', 'items', 'notes',
            'subtotal', 'total_discount', 'total_amount', 'currency',
            'creation_date', 'update_date'
        ]

        read_only_fields = [
            'id', 'cart_uuid', 'user', 'user_details', 'session_key',
            'total_items', 'total_price', 'is_active', 'expires_at',

            'is_expired', 'items_count', 'items', 'notes',

            'subtotal', 'total_discount', 'total_amount', 'currency',

            'creation_date', 'update_date'

        ]



    def to_representation(self, instance):

        """Personalizar la representación para usar cart_uuid como identificador principal"""

        representation = super().to_representation(instance)

        cart_uuid = representation.pop('cart_uuid')

        new_representation = {'cart_uuid': cart_uuid}

        for key, value in representation.items():

            new_representation[key] = value

        return new_representation



    def _get_items_queryset(self, obj):

        return getattr(obj, 'items', obj.items)



    def get_subtotal(self, obj):

        items = self._get_items_queryset(obj).all()

        return sum((item.base_unit_price or item.unit_price) * item.quantity for item in items)



    def get_total_discount(self, obj):

        items = self._get_items_queryset(obj).all()

        return sum((item.additional_discount_amount or 0) * item.quantity for item in items)



    def get_total_amount(self, obj):

        items = self._get_items_queryset(obj).all()

        return sum(item.unit_price * item.quantity for item in items)



    def get_currency(self, obj):

        return 'COP'



class CartListAdminSerializer(serializers.ModelSerializer):
    """
    Serializer para listar carritos en vista administrativa.
    """
    user = serializers.SerializerMethodField()
    user_email = serializers.SerializerMethodField()
    items_count = serializers.SerializerMethodField()
    last_activity = serializers.DateTimeField(source='update_date')
    
    class Meta:
        model = Cart
        fields = [
            'id',
            'cart_uuid',
            'user',
            'user_email',
            'total_items',
            'total_price',
            'items_count',
            'is_active',
            'creation_date',
            'last_activity',
            'expires_at'
        ]
    
    def get_user(self, obj):
        """Obtiene el username del usuario dueño del carrito"""
        if obj.user:
            return obj.user.username
        return "Anónimo"
    
    def get_user_email(self, obj):
        """Obtiene el email del usuario dueño del carrito"""
        if obj.user and hasattr(obj.user, 'email'):
            return obj.user.email
        return "Sin email"
    
    def get_items_count(self, obj):
        """Obtiene la cantidad real de items en el carrito"""
        return obj.items.filter(active=True).count()
    
