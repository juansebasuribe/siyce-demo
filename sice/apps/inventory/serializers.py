from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from apps.inventory.models import InventoryItem
from apps.inventory.models import InventoryMovement
from apps.inventory.models import InventoryReturn
from apps.inventory.models import StockAlert
from apps.inventory.repositories import InventoryMovementRepository
from apps.product.models import Product
from apps.product.serializers import ProductSimpleSerializer
from apps.warehouse.models import Location
from apps.warehouse.serializers import LocationSimpleSerializer
from apps.inventory.types import MovementType
from apps.inventory.types import ReturnReason

class InventoryItemSerializer(serializers.ModelSerializer):
    product_details = ProductSimpleSerializer(source='product', read_only=True)
    location_details = LocationSimpleSerializer(source='location', read_only=True)
    needs_restock = serializers.BooleanField(read_only=True)
    overstock = serializers.BooleanField(read_only=True)
    created_by_details = serializers.SerializerMethodField(read_only=True)
    updated_by_details = serializers.SerializerMethodField(read_only=True)
    bar_code = serializers.CharField(
        write_only=True, 
        required=False,
        help_text="Código de barras del producto (alternativo al ID del producto)"
    )
    
    # Hacer el campo product no requerido explícitamente
    product = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.all(), 
        required=False,
        help_text="ID del producto (alternativo al código de barras)"
    )
    
    class Meta:
        model = InventoryItem
        fields = [
            'id', 'product', 'product_details', 'location', 'location_details',
            'quantity', 'min_quantity', 'max_quantity', 'flooor', 'aisle', 'shelf', 'bin',
            'columnn', 'last_restocked', 'needs_restock', 'overstock', 'bar_code',
            'active', 'creation_date', 'update_date', 'created_by', 'created_by_details',
            'updated_by', 'updated_by_details', 'user_modification', 'modification_date', 'changes'
        ]
        read_only_fields = [
            'creation_date', 'update_date', 'needs_restock', 'overstock',
            'created_by', 'updated_by', 'user_modification', 'modification_date',
            'changes', 'product_details', 'location_details'
        ]
        extra_kwargs = {
            'location': {'required': True}  # Location sigue siendo requerido
        }
    
    def validate(self, data):
        """Validación personalizada"""
        # Validaciones de cantidades
        min_quantity = data.get('min_quantity', 0)
        max_quantity = data.get('max_quantity', 0)
        
        if min_quantity > max_quantity > 0:
            raise serializers.ValidationError({
                "min_quantity": "La cantidad mínima no puede ser mayor que la máxima"
            })
        
        # Validar que quantity no sea negativa
        quantity = data.get('quantity', 0)
        if quantity < 0:
            raise serializers.ValidationError({
                "quantity": "La cantidad no puede ser negativa"
            })
        
        # Validar product vs bar_code
        product = data.get('product')
        bar_code = data.get('bar_code')
        
        if product and bar_code:
            raise serializers.ValidationError({
                "non_field_errors": "Solo se debe proporcionar 'product' (ID) o 'bar_code', no ambos."
            })
        
        if not product and not bar_code:
            raise serializers.ValidationError({
                "non_field_errors": "Se debe proporcionar 'product' (ID) o 'bar_code'."
            })
        
        # Buscar producto por bar_code
        if bar_code and not product:
            try:
                product = Product.objects.get(bar_code=bar_code, active=True)
                data['product'] = product
                # Remover bar_code de los datos validados
                if 'bar_code' in data:
                    del data['bar_code']
            except Product.DoesNotExist:
                raise serializers.ValidationError({
                    "bar_code": "No existe un producto activo con este código de barras."
                })
        
        return data
    
    def create(self, validated_data):
        """
        Sobrescribir create para asignar created_by automáticamente
        """
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            validated_data['created_by'] = request.user
        
        return super().create(validated_data)
    
    def update(self, instance, validated_data):
        """
        Sobrescribir update para asignar updated_by automáticamente
        """
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            validated_data['updated_by'] = request.user
        
        return super().update(instance, validated_data)
    
    def get_created_by_details(self, obj):
        """Detalles del usuario creador"""
        if obj.created_by:
            return {
                'id': obj.created_by.id,
                'username': obj.created_by.username,
                'email': obj.created_by.email,
                'first_name': obj.created_by.first_name,
                'last_name': obj.created_by.last_name
            }
        return None
    
    def get_updated_by_details(self, obj):
        """Detalles del usuario que actualizó"""
        if obj.updated_by:
            return {
                'id': obj.updated_by.id,
                'username': obj.updated_by.username,
                'email': obj.updated_by.email,
                'first_name': obj.updated_by.first_name,
                'last_name': obj.updated_by.last_name
            }
        return None

class InventoryMovementListSerializer(serializers.ModelSerializer):
    """Serializer simplificado para listar movimientos con códigos"""
    
    product_name = serializers.CharField(source='product.name', read_only=True)
    product_barcode = serializers.CharField(source='product.bar_code', read_only=True)
    from_location_name = serializers.CharField(source='from_location.name', read_only=True)
    to_location_name = serializers.CharField(source='to_location.name', read_only=True)
    movement_type_display = serializers.CharField(source='get_movement_type_display', read_only=True)
    
    # Campos para escritura - USAR SOLO barcode_scanned
    barcode_scanned = serializers.CharField(write_only=True, required=True)
    
    class Meta:
        model = InventoryMovement
        fields = [
            'id', 'movement_code', 'product', 'product_name', 'product_barcode',
            'from_location', 'from_location_name', 'to_location', 'to_location_name',
            'movement_type', 'movement_type_display', 'quantity', 'barcode_scanned',
            'reference_number', 'notes', 'creation_date', 'update_date'
        ]
        read_only_fields = [
            'id', 'movement_code', 'product', 'from_location', 'to_location',
            'creation_date', 'update_date', 'created_by', 'updated_by'
        ]
    
    def validate(self, data):
        """Validación CORREGIDA"""
        movement_type = data.get('movement_type')
        quantity = data.get('quantity')
        barcode_scanned = data.get('barcode_scanned')
        
        # Validaciones básicas
        if not barcode_scanned:
            raise serializers.ValidationError({
                "barcode_scanned": "El código de barras del producto es requerido"
            })
        
        if quantity is None or quantity <= 0:
            raise serializers.ValidationError({
                "quantity": "La cantidad debe ser mayor a cero"
            })
        
        # Verificar que el producto existe
        try:
            product = Product.objects.get(bar_code=barcode_scanned, active=True)
            data['_product'] = product  # Guardar producto para usar en create
        except Product.DoesNotExist:
            raise serializers.ValidationError({
                "barcode_scanned": f"No existe un producto activo con código: {barcode_scanned}"
            })
        
        # Validaciones de ubicaciones según tipo de movimiento
        if movement_type == MovementType.TRANSFER:
            if not data.get('from_location') or not data.get('to_location'):
                raise serializers.ValidationError({
                    "detail": "Las transferencias requieren ubicación de origen y destino"
                })
        
        elif movement_type == MovementType.EXIT:
            if not data.get('from_location'):
                raise serializers.ValidationError({
                    "detail": "Las salidas requieren ubicación de origen"
                })
        
        elif movement_type in [MovementType.ENTRY, MovementType.ADJUSTMENT]:
            if not data.get('to_location'):
                raise serializers.ValidationError({
                    "detail": f"Los movimientos de tipo {movement_type} requieren ubicación de destino"
                })
        
        return data
    
    @transaction.atomic
    def create(self, validated_data):
        """Crear movimiento CON MANEJO DE TRANSACCIÓN"""
        try:
            # Extraer datos
            barcode_scanned = validated_data.pop('barcode_scanned')
            product = validated_data.pop('_product')  # Producto obtenido en validate
            
            # Obtener usuario del request
            request = self.context.get('request')
            user = request.user if request and request.user.is_authenticated else None
            
            # Crear el movimiento
            movement = InventoryMovement.objects.create(
                product=product,
                barcode_scanned=True,  # Porque usamos barcode
                created_by=user,
                **validated_data
            )
            
            # Actualizar inventario (esto debe estar en una señal o método del modelo)
            self._update_inventory(movement)
            
            return movement
            
        except Exception as e:
            # Esto hará rollback automático de la transacción
            error_msg = str(e)
            if 'transaction' in error_msg.lower():
                error_msg = "Error de transacción en el movimiento de inventario"
            raise serializers.ValidationError({"detail": error_msg})
    
    def _update_inventory(self, movement):
        """Actualizar inventario basado en el movimiento"""
        try:
            from apps.inventory.models import InventoryItem
            
            if movement.movement_type == MovementType.ENTRY:
                # ENTRADA: Añadir a la ubicación destino
                inventory_item, created = InventoryItem.objects.get_or_create(
                    product=movement.product,
                    location=movement.to_location,
                    defaults={'quantity': 0}
                )
                inventory_item.add_quantity(movement.quantity, user=movement.created_by)
                
            elif movement.movement_type == MovementType.EXIT:
                # SALIDA: Remover de la ubicación origen
                try:
                    inventory_item = InventoryItem.objects.get(
                        product=movement.product,
                        location=movement.from_location
                    )
                    inventory_item.remove_quantity(movement.quantity, user=movement.created_by)
                except InventoryItem.DoesNotExist:
                    raise DjangoValidationError("No hay stock suficiente en la ubicación de origen")
            
            elif movement.movement_type == MovementType.TRANSFER:
                # TRANSFERENCIA: Remover de origen y añadir a destino
                try:
                    # Remover de origen
                    from_item = InventoryItem.objects.get(
                        product=movement.product,
                        location=movement.from_location
                    )
                    from_item.remove_quantity(movement.quantity, user=movement.created_by)
                    
                    # Añadir a destino
                    to_item, created = InventoryItem.objects.get_or_create(
                        product=movement.product,
                        location=movement.to_location,
                        defaults={'quantity': 0}
                    )
                    to_item.add_quantity(movement.quantity, user=movement.created_by)
                    
                except InventoryItem.DoesNotExist:
                    raise DjangoValidationError("No hay stock suficiente en la ubicación de origen para transferir")
            
            elif movement.movement_type == MovementType.ADJUSTMENT:
                # AJUSTE: Establecer cantidad específica en destino
                inventory_item, created = InventoryItem.objects.get_or_create(
                    product=movement.product,
                    location=movement.to_location,
                    defaults={'quantity': 0}
                )
                inventory_item.update_quantity(movement.quantity, user=movement.created_by)
                
        except DjangoValidationError as e:
            raise  # Re-lanzar errores de validación
        except Exception as e:
            raise DjangoValidationError(f"Error actualizando inventario: {str(e)}")
        
class InventoryMovementSerializer(serializers.ModelSerializer):
    """Serializer para crear movimientos con ubicación específica"""
    
    product_barcode = serializers.CharField(write_only=True, required=True)
    to_location_code = serializers.CharField(write_only=True, required=False)
    from_location_code = serializers.CharField(write_only=True, required=False)  # <-- agregar

    
    # ✅ NUEVOS CAMPOS para ubicación específica
    flooor = serializers.CharField(
        write_only=True, 
        required=False, 
        allow_blank=True,
        max_length=50,
        help_text="Piso donde se ubicará el producto"
    )
    aisle = serializers.CharField(
        write_only=True, 
        required=False, 
        allow_blank=True,
        max_length=50,
        help_text="Pasillo donde se ubicará el producto"
    )
    shelf = serializers.CharField(
        write_only=True, 
        required=False, 
        allow_blank=True,
        max_length=50,
        help_text="Estante donde se ubicará el producto"
    )
    bin = serializers.CharField(
        write_only=True, 
        required=False, 
        allow_blank=True,
        max_length=50,
        help_text="Fila del contenedor donde se ubicará el producto"
    )
    columnn = serializers.CharField(
        write_only=True, 
        required=False, 
        allow_blank=True,
        max_length=50,
        help_text="Columna del contenedor donde se ubicará el producto"
    )
    
    class Meta:
        model = InventoryMovement
        fields = [
            'id', 'movement_type', 'quantity', 'product_barcode', 'to_location_code',
            'from_location_code', 'flooor', 'aisle', 'shelf', 'bin', 'columnn',  # ✅ Campos de ubicación
            'reference_number', 'notes', 'creation_date'
        ]
        read_only_fields = ['id', 'creation_date']
    
    def validate(self, data):
        """Validación extendida con campos de ubicación"""
        movement_type = data.get('movement_type')
        quantity = data.get('quantity')
        product_barcode = data.get('product_barcode')
        to_location_code = data.get('to_location_code')
        from_location_code = data.get('from_location_code')

        
        
        # Validar producto
        try:
            product = Product.objects.get(bar_code=product_barcode, active=True)
            data['_product'] = product
        except Product.DoesNotExist:
            raise serializers.ValidationError({
                "product_barcode": f"Producto con código {product_barcode} no encontrado"
            })
        
        # Validar ubicaciones según tipo de movimiento
        if movement_type == MovementType.ENTRY:
            if not to_location_code:
                raise serializers.ValidationError({
                    "to_location_code": "La ubicación destino es requerida para entradas"
                })
        elif movement_type in [MovementType.EXIT, MovementType.TRANSFER, MovementType.ADJUSTMENT]:
            if not from_location_code:
                raise serializers.ValidationError({
                    "from_location_code": "La ubicación de origen es requerida"
                })
            if movement_type == MovementType.TRANSFER and not to_location_code:
                raise serializers.ValidationError({
                    "to_location_code": "La ubicación destino es requerida para transferencias"
                })

        
        # ✅ Validar que si se proporciona alguno de aisle/shelf/bin, se proporcione to_location_code
        has_location_details = any([data.get('flooor'), data.get('aisle'), data.get('shelf'), data.get('bin'), data.get('columnn')])
        if has_location_details and not to_location_code:
            raise serializers.ValidationError({
                "to_location_code": "Debe proporcionar una ubicación destino cuando especifica detalles de ubicación (flooor/aisle/shelf/bin/columnn)"
            })
        
        if quantity <= 0:
            raise serializers.ValidationError({
                "quantity": "La cantidad debe ser mayor a cero"
            })
        # Resolver ubicación de origen
        if from_location_code:
            try:
                data['_from_location'] = Location.objects.get(code=from_location_code, active=True)
            except Location.DoesNotExist:
                raise serializers.ValidationError({
                    "from_location_code": f"Ubicación {from_location_code} no encontrada"
                })
                
        # Resolver ubicación de destino
        if to_location_code:
            try:
                data['_to_location'] = Location.objects.get(code=to_location_code, active=True)
            except Location.DoesNotExist:
                raise serializers.ValidationError({
                    "to_location_code": f"Ubicación {to_location_code} no encontrada"
                })

        
        return data
    
    @transaction.atomic
    def create(self, validated_data):
        """
        Crear movimiento con actualización de ubicación específica
        """
        try:
            
            # Extraer datos específicos para escritura
            product_barcode = validated_data.pop('product_barcode', None)
            from_location_code = validated_data.pop('from_location_code', None)
            to_location_code = validated_data.pop('to_location_code', None)
            flooor = validated_data.pop('flooor', '')
            aisle = validated_data.pop('aisle', '')
            shelf = validated_data.pop('shelf', '')
            bin = validated_data.pop('bin', '')
            columnn = validated_data.pop('columnn', '')
            
            # Obtener objetos relacionados
            product = validated_data.pop('_product', None)
            from_location = validated_data.pop('_from_location', None)
            to_location = validated_data.pop('_to_location', None)

            
            # Validaciones críticas
            if not product:
                raise serializers.ValidationError({"product_barcode": "Producto no encontrado"})
            
            # Obtener usuario
            request = self.context.get('request')
            user = request.user if request and request.user.is_authenticated else None
            
            #print(f"🎯 Creando movimiento: {validated_data.get('movement_type')} - {product.bar_code}")
            #print(f"📍 Ubicación: {to_location_code} - Aisle: {aisle}, Shelf: {shelf}, Bin: {bin}")
            
            # ✅ CREAR el movimiento
            movement = InventoryMovement.objects.create(
                product=product,
                from_location=from_location,
                to_location=to_location,
                created_by=user,
                barcode_scanned=True,
                **validated_data
            )

            
            #print(f"✅ Movimiento creado: {movement.movement_code}")
            
            # ✅ ACTUALIZAR la ubicación específica si se proporcionó
            if to_location and (aisle or shelf or bin):
                self._update_inventory_location(product, to_location, flooor, aisle, shelf, bin, columnn, user)
            
            return movement
            
        except Exception as e:
            #print(f"❌ Error en serializer create: {str(e)}")
            raise serializers.ValidationError({"detail": f"Error creando movimiento: {str(e)}"})
    
    def _update_inventory_location(self, product, location, flooor, aisle, shelf, bin, columnn, user):
        """
        Actualizar los detalles de ubicación específica en el InventoryItem
        """
        try:
            from apps.inventory.models import InventoryItem
            
            # Buscar o crear el InventoryItem para esta combinación producto/ubicación
            inventory_item, created = InventoryItem.objects.get_or_create(
                product=product,
                location=location,
                defaults={
                    'quantity': 0,  # Se actualizará con el movimiento
                    'flooor': flooor,
                    'aisle': aisle,
                    'shelf': shelf,
                    'bin': bin,
                    'columnn': columnn,
                    'created_by': user
                }
            )
            
            # Si ya existe, actualizar los campos de ubicación
            if not created:
                update_fields = []
                
                if flooor and inventory_item.aisle != flooor:
                    inventory_item.flooor = flooor
                    update_fields.append('flooor')
                    
                if aisle and inventory_item.aisle != aisle:
                    inventory_item.aisle = aisle
                    update_fields.append('aisle')
                
                if shelf and inventory_item.shelf != shelf:
                    inventory_item.shelf = shelf
                    update_fields.append('shelf')
                
                if bin and inventory_item.bin != bin:
                    inventory_item.bin = bin
                    update_fields.append('bin')
                
                if columnn and inventory_item.columnn != columnn:
                    inventory_item.columnn = columnn
                    update_fields.append('columnn')
                
                if update_fields:
                    inventory_item.user_modification = user
                    inventory_item.save(update_fields=update_fields)
                    print(f"✅ Ubicación actualizada: Floor={flooor} Aisle={aisle}, Shelf={shelf}, Bin={bin}, Columna={columnn}")
            
            #print(f"✅ Ubicación configurada para {product.name} en {location.name}")
            
        except Exception as e:
            print("Advertencia: No se pudo actualizar la ubicación: {str(e)}")
            # No lanzamos excepción porque el movimiento ya se creó exitosamente
    
class InventoryReturnSerializer(serializers.ModelSerializer):
    movement_details = InventoryMovementSerializer(source='movement', read_only=True)
    reason_display = serializers.CharField(source='get_reason_display', read_only=True)
    
    class Meta:
        model = InventoryReturn
        fields = [
            'id', 'product', 'from_location', 'to_location', 'quantity',
            'reason', 'reason_display', 'reason_details', 'provider',
            'movement', 'movement_details', 'creation_date', 'update_date'
        ]
        read_only_fields = ['creation_date', 'update_date']
    
    def validate_reason(self, value):
        """Validar que la razón de devolución sea válida"""
        if value not in ReturnReason.values:
            raise serializers.ValidationError("Razón de devolución no válida")
        return value

class InventoryMovementDetailSerializer(serializers.ModelSerializer):
    """Serializer detallado para InventoryMovement"""
    
    product_name = serializers.CharField(source='product.name')
    product_barcode = serializers.CharField(source='product.bar_code')
    product_description = serializers.CharField(source='product.description', allow_null=True)
    
    from_location_name = serializers.CharField(source='from_location.name', allow_null=True)
    from_location_code = serializers.CharField(source='from_location.code', allow_null=True)
    from_location_full_path = serializers.SerializerMethodField()
    
    to_location_name = serializers.CharField(source='to_location.name', allow_null=True)
    to_location_code = serializers.CharField(source='to_location.code', allow_null=True)
    to_location_full_path = serializers.SerializerMethodField()
    
    movement_type_display = serializers.CharField(source='get_movement_type_display')
    
    created_by_name = serializers.CharField(source='created_by.get_full_name', allow_null=True)
    updated_by_name = serializers.CharField(source='updated_by.get_full_name', allow_null=True)
    
    class Meta:
        model = InventoryMovement
        fields = [
            'id', 'movement_code', 'product', 'product_name', 'product_barcode', 'product_description',
            'from_location', 'from_location_name', 'from_location_code', 'from_location_full_path',
            'to_location', 'to_location_name', 'to_location_code', 'to_location_full_path',
            'movement_type', 'movement_type_display', 'quantity', 'reference_number', 
            'notes', 'barcode_scanned', 'creation_date', 'update_date',
            'created_by', 'created_by_name', 'updated_by', 'updated_by_name'
        ]
    
    def get_from_location_full_path(self, obj):
        if obj.from_location:
            return f"{obj.from_location.warehouse.name} - {obj.from_location.name}"
        return None
    
    def get_to_location_full_path(self, obj):
        if obj.to_location:
            return f"{obj.to_location.warehouse.name} - {obj.to_location.name}"
        return None
    
class StockAlertSerializer(serializers.ModelSerializer):
    inventory_item_details = InventoryItemSerializer(source='inventory_item', read_only=True)
    alert_type_display = serializers.CharField(source='get_alert_type_display', read_only=True)
    
    class Meta:
        model = StockAlert
        fields = [
            'id', 'inventory_item', 'inventory_item_details', 'alert_type',
            'alert_type_display', 'message', 'is_resolved', 'resolved_date',
            'creation_date', 'update_date'
        ]
        read_only_fields = ['creation_date', 'update_date']

class InventoryProductLocationSerializer(serializers.ModelSerializer):
    """
    Serializer para consultar la ubicación específica de productos en el inventario
    """
    product_name = serializers.CharField(source='product.name', read_only=True)
    product_barcode = serializers.CharField(source='product.bar_code', read_only=True)
    location_name = serializers.CharField(source='location.name', read_only=True)
    location_code = serializers.CharField(source='location.code', read_only=True)
    
    class Meta:
        model = InventoryItem
        fields = [
            'id',
            'product', 'product_name', 'product_barcode',
            'location', 'location_name', 'location_code',
            'flooor', 'aisle', 'shelf', 'bin', 'columnn', 'quantity',
            'min_quantity', 'max_quantity', 'overstock',
            'last_restocked', 'creation_date', 'update_date'
        ]
        read_only_fields = ['creation_date', 'update_date']
