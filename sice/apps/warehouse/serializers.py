from rest_framework import serializers
from django.db.models import Count, Sum, Avg, F

from apps.warehouse.models import Location
from apps.warehouse_roles.models import WarehouseAssignment

class LocationSerializer(serializers.ModelSerializer):
    current_capacity_usage = serializers.ReadOnlyField()
    
    class Meta:
        model = Location
        exclude = ['created_by', 'updated_by', 'user_modification', 'modification_date', 'changes']
        read_only_fields = ['creation_date', 'update_date', 'active']

class LocationSimpleSerializer(serializers.ModelSerializer):
    """
    Serializer simplificado para ubicaciones, usado en listas y relaciones
    """
    class Meta:
        model = Location
        fields = ['id', 'name', 'code', 'type', 'is_active']
        read_only_fields = ['id', 'name', 'code', 'type', 'is_active']

class LocationCreateSerializer(serializers.ModelSerializer):
    """
    Serializer específico para creación de ubicaciones
    """
    class Meta:
        model = Location
        fields = [
            'name', 'code', 'type', 'address', 'contact_person',
            'contact_phone', 'contact_email', 'capacity', 'notes'
        ]

class LocationUpdateSerializer(serializers.ModelSerializer):
    """
    Serializer específico para actualización de ubicaciones
    """
    class Meta:
        model = Location
        fields = [
            'name', 'type', 'address', 'contact_person',
            'contact_phone', 'contact_email', 'capacity', 'notes', 'is_active'
        ]

class LocationCapacitySerializer(serializers.Serializer):
    """
    Serializer para reportes de capacidad de ubicaciones
    """
    id = serializers.IntegerField()
    name = serializers.CharField()
    code = serializers.CharField()
    type = serializers.CharField()
    capacity = serializers.IntegerField()
    current_stock = serializers.IntegerField()
    capacity_usage = serializers.FloatField()
    item_count = serializers.IntegerField()

class LocationTypeSerializer(serializers.Serializer):
    """
    Serializer para estadísticas por tipo de ubicación
    """
    type = serializers.CharField()
    count = serializers.IntegerField()
    total_capacity = serializers.IntegerField()
    average_usage = serializers.FloatField(required=False)
    
class LocationInventorySerializer(serializers.ModelSerializer):
    """
    Serializer para mostrar el inventario de una ubicación específica
    """
    inventory_items = serializers.SerializerMethodField()
    total_items = serializers.SerializerMethodField()
    total_products = serializers.SerializerMethodField()
    capacity_usage = serializers.SerializerMethodField()
    
    class Meta:
        model = Location
        fields = [
            'id', 'name', 'code', 'type', 'capacity', 
            'inventory_items', 'total_items', 'total_products', 'capacity_usage'
        ]
    
    def get_inventory_items(self, obj):
        # Importación diferida para evitar circularidad
        from apps.inventory.serializers import SimpleInventoryItemSerializer
        items = obj.inventory_items.all()
        return SimpleInventoryItemSerializer(items, many=True).data
    
    def get_total_items(self, obj):
        return sum(item.quantity for item in obj.inventory_items.all())
    
    def get_total_products(self, obj):
        return obj.inventory_items.values('product').distinct().count()
    
    def get_capacity_usage(self, obj):
        if not obj.capacity:
            return 0
        total_items = self.get_total_items(obj)
        return (total_items / obj.capacity) * 100

class LocationInventoryDetailSerializer(serializers.ModelSerializer):
    """
    Serializer detallado para el inventario de una ubicación
    """
    inventory_items = serializers.SerializerMethodField()
    low_stock_items = serializers.SerializerMethodField()
    overstock_items = serializers.SerializerMethodField()
    
    class Meta:
        model = Location
        fields = [
            'id', 'name', 'code', 'type', 'capacity',
            'inventory_items', 'low_stock_items', 'overstock_items'
        ]
    
    def get_inventory_items(self, obj):
        # Importación diferida para evitar circularidad
        from apps.inventory.serializers import InventoryItemSerializer
        items = obj.inventory_items.all()
        return InventoryItemSerializer(items, many=True).data
    
    def get_low_stock_items(self, obj):
        # Importación diferida para evitar circularidad
        from apps.inventory.serializers import InventoryItemSerializer
        # Items que necesitan reabastecimiento
        items = obj.inventory_items.filter(quantity__lte=F('min_quantity'))
        return InventoryItemSerializer(items, many=True).data
    
    def get_overstock_items(self, obj):
        # Importación diferida para evitar circularidad
        from apps.inventory.serializers import InventoryItemSerializer
        # Items con exceso de stock
        items = obj.inventory_items.filter(quantity__gt=F('max_quantity'))
        return InventoryItemSerializer(items, many=True).data
  
class LocationStockAlertResponseSerializer(serializers.Serializer):
    """
    Serializer para la respuesta de alertas de stock de una ubicación
    """
    location = serializers.DictField()
    low_stock = serializers.DictField()
    overstock = serializers.DictField()
    need_reorder = serializers.DictField()

class LocationInventoryTransferSerializer(serializers.Serializer):
    """
    Serializer para validar los datos de transferencia de inventario
    """
    product_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)
    to_location_id = serializers.IntegerField()

    def validate_product_id(self, value):
        # Validar que el producto existe y está activo
        from apps.product.models import Product
        try:
            product = Product.objects.get(pk=value, active=True)
        except Product.DoesNotExist:
            raise serializers.ValidationError("Producto no encontrado")
        return value

    def validate_to_location_id(self, value):
        # Validar que la ubicación de destino existe y está activa
        try:
            location = Location.objects.get(pk=value, is_active=True)
        except Location.DoesNotExist:
            raise serializers.ValidationError("Ubicación de destino no encontrada")
        return value

class TransferResponseSerializer(serializers.Serializer):
    """
    Serializer para la respuesta de transferencia exitosa
    """
    message = serializers.CharField()
    movement_id = serializers.IntegerField()
    from_stock = serializers.IntegerField()
    to_stock = serializers.IntegerField()
    
class SimpleLocationSerializer(serializers.ModelSerializer):
    """
    Serializer simplificado para el modelo Location
    """
    class Meta:
        model = Location
        fields = [
            'id',
            'name', 
            'code',
            'type'
        ]


class AssignedWarehouseSerializer(serializers.ModelSerializer):
    """
    Serializer para warehouses/locations asignados
    """
    warehouse_id = serializers.IntegerField(source='warehouse.id')
    warehouse_name = serializers.CharField(source='warehouse.name')
    warehouse_code = serializers.CharField(source='warehouse.code')
    warehouse_type = serializers.CharField(source='warehouse.type')
    role_name = serializers.CharField(source='role.name')

    class Meta:
        model = WarehouseAssignment
        fields = [
            'warehouse_id',
            'warehouse_name',
            'warehouse_code',
            'warehouse_type',
            'role_name',
            'assigned_date'
        ]
        
class UserWarehouseAssignmentSerializer(serializers.ModelSerializer):
    """
    Serializer para mostrar usuarios con sus asignaciones a warehouses
    """
    user_id = serializers.IntegerField(source='user.id')
    username = serializers.CharField(source='user.username')
    email = serializers.CharField(source='user.email')
    first_name = serializers.CharField(source='user.first_name')
    last_name = serializers.CharField(source='user.last_name')
    warehouse_name = serializers.CharField(source='warehouse.name')  # ✅ Usar 'warehouse'
    warehouse_id = serializers.IntegerField(source='warehouse.id')    # ✅ Usar 'warehouse'
    warehouse_code = serializers.CharField(source='warehouse.code')   # ✅ Usar 'warehouse'
    warehouse_type = serializers.CharField(source='warehouse.type')   # ✅ Usar 'warehouse'
    role = serializers.CharField(source='role.name')
    assigned_by_username = serializers.CharField(source='assigned_by.username', read_only=True)
    
    class Meta:
        model = WarehouseAssignment
        fields = [
            'id',
            'user_id',
            'username',
            'email',
            'first_name', 
            'last_name',
            'warehouse_id',      # ✅ Usar 'warehouse'
            'warehouse_name',    # ✅ Usar 'warehouse'
            'warehouse_code',    # ✅ Usar 'warehouse'
            'warehouse_type',    # ✅ Usar 'warehouse'
            'role',
            'assigned_date',
            'assigned_by_username',
            'is_active'
        ]


