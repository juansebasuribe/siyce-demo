# apps/inventory/repositories.py
from django.core.exceptions import ObjectDoesNotExist
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import models, transaction
from django.db.models import Max
from django.db.models import Q
from django.utils import timezone

from apps.inventory.models import InventoryItem
from apps.inventory.models import InventoryMovement
from apps.inventory.types import MovementType
from apps.product.models import Product
from apps.warehouse.models import Location


class InventoryMovementRepository:
    """
    Repository pattern para operaciones de InventoryMovement usando bar_code
    """
    
    @staticmethod
    def get_all_movements():
        """Obtener todos los movimientos - SIN TRANSACCIÓN"""
        return InventoryMovement.objects.select_related(
            'product', 'from_location', 'to_location', 'created_by'
        ).order_by('-creation_date')
        
    @staticmethod
    def get_movements_by_location_code(location_code):
        """
        Obtener movimientos por código de ubicación (tanto origen como destino)
        """
        return InventoryMovement.objects.select_related(
            'product', 'from_location', 'to_location', 'created_by'
        ).filter(
            Q(from_location__code=location_code) | Q(to_location__code=location_code)
        ).order_by('-creation_date')
        
    @staticmethod
    def get_by_movement_code(movement_code):
        """
        Obtener un movimiento específico por su código único
        """
        try:
            return InventoryMovement.objects.select_related(
                'product', 'from_location', 'to_location', 'created_by'
            ).get(movement_code=movement_code)
        except InventoryMovement.DoesNotExist:
            return None
    
    @staticmethod
    @transaction.atomic
    def create_movement(user, **kwargs):
        """
        CORREGIDO: Crear movimiento SIN llamar a update_inventory manualmente
        """
        try:
            from .models import InventoryMovement
            from apps.product.models import Product
            
            # Validar producto
            product_barcode = kwargs.get('product_barcode')
            product = Product.objects.get(bar_code=product_barcode, active=True)
            
            #print(f"🎯 Repository: Creando movimiento para {product_barcode}")
            
            # ✅ SOLO crear el movimiento - el save() del modelo manejará el inventario
            movement = InventoryMovement.objects.create(
                product=product,
                created_by=user,
                barcode_scanned=True,
                movement_type=kwargs.get('movement_type'),
                quantity=kwargs.get('quantity'),
                reference_number=kwargs.get('reference_number', ''),
                notes=kwargs.get('notes', ''),
                from_location_id=kwargs.get('from_location_id'),
                to_location_id=kwargs.get('to_location_id')
            )
            
            #print(f"✅ Repository: Movimiento {movement.movement_code} creado exitosamente")
            
            return movement
            
        except Product.DoesNotExist:
            raise DjangoValidationError(f"Producto con código {product_barcode} no encontrado")
        except Exception as e:
            raise DjangoValidationError(f"Error creando movimiento: {str(e)}")

class InventoryItemRepository:
    """
    Repository pattern para operaciones de InventoryItem usando bar_code
    """
    
    @staticmethod
    def get_product_by_barcode(bar_code):
        """Obtener producto por código de barras"""
        try:
            return Product.objects.get(bar_code=bar_code, active=True)
        except Product.DoesNotExist:
            return None
    
    @staticmethod
    def get_location_by_code(location_code):
        """Obtener ubicación por código"""
        try:
            return Location.objects.get(code=location_code, active=True)
        except Location.DoesNotExist:
            return None
    
    @staticmethod
    def get_by_product_barcode_and_location_code(product_barcode, location_code):
        """Obtener item por código de barras del producto y código de ubicación"""
        try:
            product = InventoryItemRepository.get_product_by_barcode(product_barcode)
            location = InventoryItemRepository.get_location_by_code(location_code)
            
            if not product or not location:
                return None
                
            return InventoryItem.objects.select_related(
                'product', 'location', 'created_by', 'updated_by', 'user_modification'
            ).get(
                product=product, 
                location=location, 
                active=True
            )
        except InventoryItem.DoesNotExist:
            return None
    
    @staticmethod
    def create_inventory_item_by_codes(user, product_barcode, location_code, **kwargs):
        """Crear nuevo inventory item usando códigos"""
        product = InventoryItemRepository.get_product_by_barcode(product_barcode)
        location = InventoryItemRepository.get_location_by_code(location_code)
        
        if not product:
            raise DjangoValidationError(f"No existe un producto activo con el código de barras: {product_barcode}")
        
        if not location:
            raise DjangoValidationError(f"No existe una ubicación activa con el código: {location_code}")
        
        # Verificar si ya existe
        existing_item = InventoryItemRepository.get_by_product_barcode_and_location_code(
            product_barcode, location_code
        )
        
        if existing_item:
            raise DjangoValidationError("Ya existe un item de inventario para este producto en la ubicación especificada")
        
        return InventoryItem.objects.create(
            created_by=user,
            product=product,
            location=location,
            **kwargs
        )
    
    # Mantener métodos existentes pero añadir versión con códigos
    @staticmethod
    def get_active_items():
        """Obtener todos los items activos con relaciones optimizadas"""
        queryset = InventoryItem.objects.select_related(
            'product', 'location', 'created_by', 'updated_by', 'user_modification'
        ).filter(active=True)
        return InventoryItemRepository._order_queryset(queryset)
    
    @staticmethod
    def get_by_id(item_id):
        """Obtener item por ID"""
        try:
            return InventoryItem.objects.select_related(
                'product', 'location', 'created_by', 'updated_by', 'user_modification'
            ).get(id=item_id, active=True)
        except InventoryItem.DoesNotExist:
            return None
    
    @staticmethod
    def get_by_product_and_location(product_id, location_id):
        """Obtener item por producto y ubicación"""
        try:
            return InventoryItem.objects.select_related(
                'product', 'location', 'created_by', 'updated_by', 'user_modification'
            ).get(
                product_id=product_id, 
                location_id=location_id, 
                active=True
            )
        except InventoryItem.DoesNotExist:
            return None
    
    @staticmethod
    def get_or_create_item(product, location, defaults=None):
        """Obtener o crear item de inventario"""
        if defaults is None:
            defaults = {'quantity': 0}
        
        return InventoryItem.objects.get_or_create(
            product=product,
            location=location,
            defaults=defaults
        )
    
    @staticmethod
    def create_inventory_item(user, **kwargs):
        """Crear nuevo inventory item con validación"""
        # Verificar si ya existe un item para la misma combinación
        existing_item = InventoryItemRepository.get_by_product_and_location(
            kwargs.get('product').id if kwargs.get('product') else None,
            kwargs.get('location').id if kwargs.get('location') else None
        )
        
        if existing_item:
            raise DjangoValidationError("Ya existe un item de inventario para este producto en la ubicación especificada")
        
        return InventoryItem.objects.create(created_by=user, **kwargs)
    
    @staticmethod
    def update_inventory_item(item, user, **kwargs):
        """Actualizar inventory item"""
        for key, value in kwargs.items():
            setattr(item, key, value)
        
        item.updated_by = user
        item.user_modification = user
        item.save()
        return item
    
    @staticmethod
    def soft_delete_inventory_item(item_id, user):
        """Eliminación lógica de inventory item"""
        item = InventoryItemRepository.get_by_id(item_id)
        if item:
            item.active = False
            item.updated_by = user
            item.user_modification = user
            item.save()
            return True
        return False

    # Los demás métodos se mantienen igual...
    @staticmethod
    def get_by_bar_code(bar_code, location_id=None):
        """Obtener items por código de barras del producto"""
        queryset = InventoryItem.objects.select_related(
            'product', 'location', 'created_by', 'updated_by', 'user_modification'
        ).filter(
            product__bar_code=bar_code,
            active=True
        )
        
        if location_id:
            queryset = queryset.filter(location_id=location_id)
            
        return InventoryItemRepository._order_queryset(queryset)
    
    @staticmethod
    def get_items_by_location(location_id):
        """Obtener items por ubicación"""
        queryset = InventoryItem.objects.select_related(
            'product', 'location', 'created_by', 'updated_by', 'user_modification'
        ).filter(location_id=location_id, active=True)
        return InventoryItemRepository._order_queryset(queryset)
    
    @staticmethod
    def get_items_needing_restock():
        """Obtener items que necesitan reabastecimiento"""
        queryset = InventoryItem.objects.select_related(
            'product', 'location'
        ).filter(
            active=True,
            quantity__lte=models.F('min_quantity')
        )
        return InventoryItemRepository._order_queryset(queryset)
    
    @staticmethod
    def get_overstocked_items():
        """Obtener items con sobrestock"""
        queryset = InventoryItem.objects.select_related(
            'product', 'location'
        ).filter(
            active=True,
            quantity__gt=models.F('max_quantity')
        )
        return InventoryItemRepository._order_queryset(queryset)
    
    @staticmethod
    def search_items(search_term):
        """Buscar items por término de búsqueda"""
        queryset = InventoryItem.objects.select_related(
            'product', 'location'
        ).filter(
            Q(product__name__icontains=search_term) |
            Q(product__bar_code__icontains=search_term) |
            Q(location__name__icontains=search_term) |
            Q(aisle__icontains=search_term) |
            Q(shelf__icontains=search_term) |
            Q(bin__icontains=search_term),
            active=True
        )
        return InventoryItemRepository._order_queryset(queryset)

    @staticmethod
    def _order_queryset(queryset):
        """Garantiza un order_by fijo para paginación"""
        return queryset.order_by('location__name', 'product__name')
