import os
from json import JSONEncoder
from decimal import Decimal
from django.utils import timezone
from rest_framework import serializers

from apps.cart.utils import calculate_price_by_role
from apps.cart.utils import get_user_main_role
from apps.cart.utils import user_can_modify_prices
from apps.product.models import Product
from apps.product.models import ProductImage
from apps.product.models import ProductProviderRelationship
from apps.product.service import PriceService
from apps.provider.serializers import SerializerProvider

class DecimalEncoder(JSONEncoder):
    """Encoder personalizado para manejar objetos Decimal en JSON"""
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)  # Convertir Decimal a float para serialización
        return super().default(obj)

   
class ProductImageSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()
    product_name = serializers.CharField(source='product.name', read_only=True)
    product_bar_code = serializers.CharField(source='product.bar_code', read_only=True)
    
    class Meta:
        model = ProductImage
        fields = [
            'id', 'image', 'image_url', 'order', 'caption', 'is_active',
            'product', 'product_name', 'product_bar_code'
        ]
        read_only_fields = ['id', 'image_url', 'product_name', 'product_bar_code']
        extra_kwargs = {
            'product': {'write_only': True}  # Producto solo para escritura, no se muestra en lectura
        }
    
    def get_image_url(self, obj):
        """Devuelve la URL completa de la imagen"""
        if obj.image and hasattr(obj.image, 'url'):
            request = self.context.get('request')
            if request is not None:
                return request.build_absolute_uri(obj.image.url)
            return obj.image.url
        return None
    
    def validate_order(self, value):
        """Validar que el orden esté entre 1 y 3"""
        if value < 1 or value > 3:
            raise serializers.ValidationError("El orden debe estar entre 1 y 3")
        return value
    
    def validate_image(self, value):
        """Validar que el archivo sea una imagen y tenga un tamaño razonable"""
        # Validar extensión del archivo
        valid_extensions = ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp']
        ext = os.path.splitext(value.name)[1].lower()
        
        if ext not in valid_extensions:
            raise serializers.ValidationError(
                "Tipo de archivo no soportado. Use: " + ", ".join(valid_extensions)
            )
        
        # Validar tamaño del archivo (máximo 5MB)
        max_size = 5 * 1024 * 1024  # 5MB
        if value.size > max_size:
            raise serializers.ValidationError("El tamaño máximo permitido es 5MB")
        
        return value
    
    def validate(self, data):
        """Validaciones adicionales a nivel de objeto"""
        # Obtener el producto del contexto si está disponible
        product = self.context.get('product')
        
        # Si estamos creando una nueva imagen, verificar el orden único
        if self.instance is None and 'order' in data:
            if product and product.additional_images.filter(
                order=data['order'], 
                is_active=True
            ).exists():
                raise serializers.ValidationError({
                    "order": "Ya existe una imagen con este orden para este producto"
                })
        
        # Verificar que no se exceda el límite de imágenes al crear una nueva
        if self.instance is None and product and product.has_max_images():
            raise serializers.ValidationError(
                "El producto ya tiene el máximo de imágenes permitidas (3)"
            )
        
        return data
    
    def create(self, validated_data):
        """Crear una nueva imagen con el producto del contexto"""
        # Obtener el producto del contexto
        product = self.context.get('product')
        if product:
            validated_data['product'] = product
        
        return super().create(validated_data)
    
    def to_representation(self, instance):
        """Personalizar la representación de la respuesta"""
        representation = super().to_representation(instance)
        
        # Si hay una solicitud en el contexto, incluir la URL completa de la imagen
        request = self.context.get('request')
        if request and 'image_url' in representation and representation['image_url']:
            representation['image_url'] = request.build_absolute_uri(representation['image_url'])
        
        return representation
        
      
class ProductProviderRelationshipSerializer(serializers.ModelSerializer):
    provider_name = serializers.CharField(source='provider.name', read_only=True)
    provider_identification = serializers.CharField(source='provider.identification_number', read_only=True)
    product_bar_code = serializers.CharField(source='product.bar_code', read_only=True)
    
    class Meta:
        model = ProductProviderRelationship
        fields = [
            'id', 'provider', 'provider_name', 'provider_identification',
            'cost_price', 'lead_time', 'minimum_order_quantity', 'is_primary',
            'product_bar_code'  # Incluir el nuevo campo
        ]
        read_only_fields = ['id', 'provider_name', 'provider_identification', 'product_bar_code']


class ProductSerializer(serializers.ModelSerializer):
    provider_relationships = ProductProviderRelationshipSerializer(many=True, read_only=True)
    primary_provider = serializers.SerializerMethodField()
    primary_cost_price = serializers.SerializerMethodField()
    profit_margin = serializers.SerializerMethodField()
    profit_value = serializers.SerializerMethodField()
    total_stock = serializers.ReadOnlyField()
    stock_by_location = serializers.SerializerMethodField()
    in_stock = serializers.ReadOnlyField()
    needs_restock = serializers.ReadOnlyField()
    
    # Campos del segundo serializer
    additional_images = ProductImageSerializer(many=True, read_only=True)
    all_images = serializers.SerializerMethodField()
    
    # Campos simples
    category_name = serializers.CharField(source='category.name', read_only=True)
    retail_price = serializers.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        coerce_to_string=False
    )
    wholesale_price = serializers.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        coerce_to_string=False
    )
    cost_price = serializers.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        coerce_to_string=False
    )
    
    # ✅ NUEVOS CAMPOS PARA PRECIOS POR ROL
    current_price = serializers.SerializerMethodField()
    can_modify_price = serializers.SerializerMethodField()
    price_modifier_role = serializers.SerializerMethodField()
    is_tt_discount = serializers.SerializerMethodField()
    discount_percentage = serializers.SerializerMethodField()
    
    created_by = serializers.PrimaryKeyRelatedField(read_only=True)
    updated_by = serializers.PrimaryKeyRelatedField(read_only=True)
    user_modification = serializers.PrimaryKeyRelatedField(read_only=True)
    
    class Meta:
        model = Product
        fields = [
            'id', 'name', 'description', 'bar_code', 'retail_price', 'wholesale_price',
            'current_price', 'cost_price', 'main_image', 'category', 'category_name', 
            'provider', 'active', 'creation_date', 'update_date', 'total_stock', 'stock_by_location',
            'in_stock', 'needs_restock', 'provider_relationships', 'primary_provider',
            'primary_cost_price', 'profit_margin', 'profit_value', 'additional_images',
            'all_images', 'created_by', 'updated_by', 'user_modification',
            'can_modify_price', 'price_modifier_role', 'is_tt_discount', 'discount_percentage'
        ]
        read_only_fields = ['creation_date', 'update_date', 'active']
    
    def get_current_price(self, obj):
        """Obtiene el precio actual según el rol del usuario"""
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return calculate_price_by_role(obj, request.user)
        return obj.retail_price
    
    def get_can_modify_price(self, obj):
        """Indica si el usuario puede modificar precios"""
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return PriceService.can_user_modify_price(request.user)
        return False
    
    def get_price_modifier_role(self, obj):
        """Indica qué rol está afectando el precio"""
        request = self.context.get('request')
        if request and request.user.is_authenticated and hasattr(request.user, 'profile'):
            profile = request.user.profile
            if profile.is_seller_tt:
                return "Vendedor T&T"
            elif profile.is_seller_executive:
                return "Vendedor Ejecutivo"
            elif profile.is_seller:
                return "Vendedor Estándar"
            elif profile.is_operator:
                return "Operario"
            elif profile.is_editor:
                return "Editor"
            elif profile.is_supervisor:
                return "Supervisor"
            elif profile.is_administrator:
                return "Administrador"
        return "Precio base"
    
    def get_is_tt_discount(self, obj):
        """Indica si se está aplicando descuento T&T"""
        request = self.context.get('request')
        if request and request.user.is_authenticated and hasattr(request.user, 'profile'):
            return request.user.profile.is_seller_tt
        return False
    
    def get_discount_percentage(self, obj):
        """Retorna el porcentaje de descuento aplicado"""
        request = self.context.get('request')
        if request and request.user.is_authenticated and hasattr(request.user, 'profile'):
            if request.user.profile.is_seller_tt:
                return 20  # 20% de descuento para T&T
        return 0

    def validate(self, data):
        """
        Reglas de negocio por rol:
        - Manager (gerente) puede crear/editar todo, incluyendo costo.
        - Vendedor ejecutivo solo puede modificar precios retail/wholesale.
        """
        request = self.context.get('request')
        user = request.user if request else None

        if not user or not user.is_authenticated or not hasattr(user, 'profile'):
            return data

        role = user.profile.role

        # Si es vendedor ejecutivo, solo permitir actualizar precios retail/wholesale
        if role == 'seller_executive' and self.instance is not None:
            allowed = {'retail_price', 'wholesale_price'}
            disallowed = set(data.keys()) - allowed
            if disallowed:
                raise serializers.ValidationError(
                    f"No tiene permisos para modificar campos: {', '.join(sorted(disallowed))}"
                )

        # Si no es manager, no permitir modificar el costo
        if role != 'manager' and 'cost_price' in data:
            raise serializers.ValidationError("Solo el gerente puede modificar el precio de costo.")

        return data
    
    # ✅ MANTENER todos los métodos existentes
    def validate_bar_code(self, value):
        """
        Validación personalizada para el código de barras que tiene en cuenta
        si es una actualización de un producto existente.
        """
        if self.instance:
            if Product.objects.filter(bar_code=value).exclude(id=self.instance.id).exists():
                raise serializers.ValidationError("Ya existe un producto con este código de barras.")
        else:
            if Product.objects.filter(bar_code=value).exists():
                raise serializers.ValidationError("Ya existe un producto con este código de barras.")
        return value
    
    def get_primary_provider(self, obj):
        primary = obj.primary_provider
        return SerializerProvider(primary).data if primary else None
    
    def get_primary_cost_price(self, obj):
        return float(obj.primary_cost_price) if obj.primary_cost_price else 0
    
    def get_profit_margin(self, obj):
        return float(obj.profit_margin) if obj.profit_margin else 0
    
    def get_profit_value(self, obj):
        return float(obj.profit_value) if obj.profit_value else 0
    
    def get_all_images(self, obj):
        return obj.get_images()
    
    def get_stock_by_location(self, obj):
        return _serialize_stock_locations(obj)

    
    def to_representation(self, instance):
        """Convertir campos Decimal a float y manejar objetos no serializables"""
        representation = super().to_representation(instance)
        
        # ✅ AGREGAR nuevos campos decimales a la conversión
        decimal_fields = [
            'retail_price', 'cost_price', 'primary_cost_price', 
            'profit_margin', 'profit_value', 'current_price'
        ]
        
        for field in decimal_fields:
            if field in representation and representation[field] is not None:
                if isinstance(representation[field], Decimal):
                    representation[field] = float(representation[field])
        
        # Manejar cualquier objeto no serializable convirtiéndolo a string
        for key, value in representation.items():
            if hasattr(value, '__dict__'):
                representation[key] = str(value)
        
        return representation
    
    # ✅ MANTENER todos los métodos de create y update existentes
    def create(self, validated_data):
        user = self.context.get('user')
        request = self.context.get('request')
        
        if user and user.is_authenticated:
            validated_data['created_by'] = user
            validated_data['updated_by'] = user
            validated_data['user_modification'] = user
        
        validated_data['changes'] = {
            'created': {
                'date': timezone.now().isoformat(),
                'user_id': user.id if user else None,
                'username': user.username if user else None,
                'action': 'created',
                'details': 'Producto creado desde API'
            }
        }
        
        providers_data = []
        if request:
            providers_data = request.data.get('providers', [])
        
        product = Product.objects.create(**validated_data)
        
        for provider_id in providers_data:
            product.add_provider(
                provider_id=provider_id,
                cost_price=validated_data['cost_price'],
                lead_time=0,
                minimum_order_quantity=1,
                is_primary=False
            )
        
        if request and 'additional_images' in request.data:
            self._process_additional_images(product, request.data.get('additional_images', []))
        
        return product
    
    def update(self, instance, validated_data):
        user = self.context.get('user')
        request = self.context.get('request')
        main_image = validated_data.get('main_image')
        
        if user and user.is_authenticated:
            validated_data['updated_by'] = user
            validated_data['user_modification'] = user
        
        changes = instance.changes or {}
        for field, new_value in validated_data.items():
            
            if field == 'main_image':
                continue
            
            if hasattr(instance, field) and getattr(instance, field) != new_value:
                old_value = getattr(instance, field)
                
                if hasattr(old_value, 'pk'):
                    old_value = old_value.pk
                if hasattr(new_value, 'pk'):
                    new_value = new_value.pk
                    
                if isinstance(old_value, Decimal):
                    old_value = float(old_value)
                if isinstance(new_value, Decimal):
                    new_value = float(new_value)
                
                if field not in changes:
                    changes[field] = []
                
                changes[field].append({
                    'date': timezone.now().isoformat(),
                    'previous': old_value,
                    'new': new_value,
                    'user_id': user.id if user else None,
                    'username': user.username if user else None
                })
                    
        validated_data['changes'] = changes
        
        product = super().update(instance, validated_data)
        
        if main_image is not None:
            product.main_image = main_image
            product.save(update_fields=['main_image'])
        
        if request and 'providers' in request.data:
            product.provider_relationships.all().delete()
            
            providers_data = request.data.get('providers', [])
            for provider_data in providers_data:
                product.add_provider(
                    provider=provider_data['provider'],
                    cost_price=provider_data['cost_price'],
                    lead_time=provider_data.get('lead_time', 0),
                    minimum_order_quantity=provider_data.get('minimum_order_quantity', 1),
                    is_primary=provider_data.get('is_primary', False)
                )
        
        if request and 'additional_images' in request.data:
            self._process_additional_images(product, request.data.get('additional_images', []))
        
        return product
    
    def _process_additional_images(self, product, images_data):
        """
        Procesa las imágenes adicionales del producto
        """
        if 'clear_existing' in images_data and images_data['clear_existing']:
            product.additional_images.all().delete()
        
        if 'new_images' in images_data:
            for image_data in images_data['new_images']:
                ProductImage.objects.create(
                    product=product,
                    image=image_data['image'],
                    order=image_data.get('order', 1),
                    caption=image_data.get('caption', '')
                )
        
        if 'updated_images' in images_data:
            for image_data in images_data['updated_images']:
                try:
                    image = ProductImage.objects.get(id=image_data['id'], product=product)
                    for attr, value in image_data.items():
                        if attr != 'id' and hasattr(image, attr):
                            setattr(image, attr, value)
                    image.save()
                except ProductImage.DoesNotExist:
                    pass

def _serialize_stock_locations(product):
    inventory_items = product.inventory_items.all() if hasattr(product, 'inventory_items') else []
    locations = []
    for item in inventory_items:
        location = getattr(item, 'location', None)
        locations.append({
            'id': item.id,
            'warehouse_id': location.id if location else None,
            'warehouse_code': location.code if location else None,
            'warehouse_name': location.name if location else None,
            'current_stock': item.quantity,
            'minimum_stock': item.min_quantity,
            'maximum_stock': item.max_quantity,
            'flooor': item.flooor,
            'aisle': item.aisle,
            'shelf': item.shelf,
            'bin': item.bin,
            'columnn': item.columnn,
            'update_date': item.update_date,
            'needs_restock': item.needs_restock,
            'overstock': item.overstock,
        })
    return locations


class ProductSimpleSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    total_stock = serializers.ReadOnlyField()
    stock_by_location = serializers.SerializerMethodField()
    in_stock = serializers.ReadOnlyField()
    needs_restock = serializers.ReadOnlyField()
    all_images = serializers.SerializerMethodField()
    
    # ✅ NUEVOS CAMPOS PARA PRECIOS POR ROL
    current_price = serializers.SerializerMethodField()
    can_modify_price = serializers.SerializerMethodField()
    price_modifier_role = serializers.SerializerMethodField()
    is_tt_discount = serializers.SerializerMethodField()
    original_price = serializers.DecimalField(
        source='retail_price', 
        max_digits=10, 
        decimal_places=2, 
        read_only=True
    )
    wholesale_price = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        read_only=True
    )
    primary_provider = serializers.SerializerMethodField()
    primary_cost_price = serializers.SerializerMethodField()
    
    class Meta:
        model = Product
        fields = [
            'id', 'name', 'description', 'bar_code', 'retail_price',
            'wholesale_price', 'current_price', 'original_price', 'cost_price', 'main_image', 
            'category', 'category_name', 'provider', 'active', 'creation_date', 'update_date', 
            'total_stock', 'stock_by_location', 'in_stock', 'needs_restock', 
            'all_images', 'primary_provider', 'primary_cost_price',
            'can_modify_price', 'price_modifier_role', 'is_tt_discount'
        ]
        read_only_fields = ['creation_date', 'update_date', 'active']
    
    def get_all_images(self, obj):
        return obj.get_images()
    
    def get_stock_by_location(self, obj):
        return _serialize_stock_locations(obj)

    
    # ✅ NUEVOS MÉTODOS PARA PRECIOS POR ROL - USANDO FUNCIONES EXISTENTES
    def get_current_price(self, obj):
        """Obtiene el precio actual según el rol del usuario"""
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return calculate_price_by_role(obj, request.user)
        return obj.retail_price
    
    def get_can_modify_price(self, obj):
        """Indica si el usuario puede modificar precios"""
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return user_can_modify_prices(request.user)
        return False
    
    def get_price_modifier_role(self, obj):
        """Indica qué rol está afectando el precio"""
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            user_role = get_user_main_role(request.user)
            if user_role == 'seller_tt':
                return "Vendedor T&T (-20%)"
            elif user_role == 'seller_executive':
                return "Vendedor Ejecutivo"
            elif user_role == 'seller':
                return "Vendedor Estándar"
            elif user_role == 'operator':
                return "Operario"
            elif user_role == 'editor':
                return "Editor"
            elif user_role == 'supervisor':
                return "Supervisor"
            elif user_role == 'manager':
                return "Gerente"
        return "Precio base"
    
    def get_is_tt_discount(self, obj):
        """Indica si se está aplicando descuento T&T"""
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            user_role = get_user_main_role(request.user)
            return user_role == 'seller_tt'
        return False
    
    def get_primary_provider(self, obj):
        primary = obj.primary_provider
        return SerializerProvider(primary).data if primary else None
    
    def get_primary_cost_price(self, obj):
        cost = obj.primary_cost_price
        return float(cost) if cost else 0
    
    def to_representation(self, instance):
        representation = super().to_representation(instance)
        
        decimal_fields = [
            'retail_price',
            'wholesale_price',
            'cost_price',
            'current_price',
            'original_price',
            'primary_cost_price'
        ]
        for field in decimal_fields:
            if field in representation and representation[field] is not None:
                if isinstance(representation[field], Decimal):
                    representation[field] = float(representation[field])

        request = self.context.get('request')
        if request and request.user.is_authenticated and hasattr(request.user, 'profile'):
            if request.user.profile.role != 'manager':
                representation.pop('cost_price', None)
        
        # Manejar objetos no serializables
        for key, value in representation.items():
            if hasattr(value, '__dict__'):
                representation[key] = str(value)
        
        return representation    


class ProviderProductSerializer(serializers.ModelSerializer):
    """Serializer completo para mostrar productos de un proveedor específico"""
    category_name = serializers.CharField(source='category.name', read_only=True)
    provider_cost = serializers.SerializerMethodField()
    is_primary_provider = serializers.SerializerMethodField()
    additional_images = ProductImageSerializer(many=True, read_only=True)
    all_images = serializers.SerializerMethodField()
    total_stock = serializers.ReadOnlyField()
    in_stock = serializers.ReadOnlyField()
    needs_restock = serializers.ReadOnlyField()
    
    class Meta:
        model = Product
        fields = [
            'id', 'name', 'description', 'bar_code', 'retail_price', 
            'cost_price', 'provider_cost', 'is_primary_provider',
            'main_image', 'category', 'category_name', 'active', 
            'creation_date', 'update_date', 'additional_images', 'all_images',
            'total_stock', 'in_stock', 'needs_restock'
        ]
        read_only_fields = ['creation_date', 'update_date', 'active']
    
    def get_provider_cost(self, obj):
        """Obtener el costo específico para este proveedor"""
        provider_id = self.context.get('provider_id')
        if provider_id:
            try:
                relationship = obj.provider_relationships.get(provider_id=provider_id)
                return float(relationship.cost_price)
            except ProductProviderRelationship.DoesNotExist:
                return None
        return None
    
    def get_is_primary_provider(self, obj):
        """Verificar si este proveedor es el principal para el producto"""
        provider_id = self.context.get('provider_id')
        if provider_id:
            try:
                relationship = obj.provider_relationships.get(provider_id=provider_id)
                return relationship.is_primary
            except ProductProviderRelationship.DoesNotExist:
                return False
        return False
    
    def get_all_images(self, obj):
        """Obtener todas las imágenes del producto"""
        return obj.get_images()
    
    def to_representation(self, instance):
        """Convertir campos Decimal a float para serialización JSON"""
        representation = super().to_representation(instance)
        
        # Convertir campos Decimal a float
        decimal_fields = ['retail_price', 'cost_price', 'provider_cost']
        for field in decimal_fields:
            if field in representation and representation[field] is not None:
                if isinstance(representation[field], Decimal):
                    representation[field] = float(representation[field])
        
        return representation
