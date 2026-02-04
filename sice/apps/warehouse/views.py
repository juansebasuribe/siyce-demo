from django.db.models import Count, Sum, Avg, F
from django_filters.rest_framework import DjangoFilterBackend
from django.shortcuts import get_object_or_404
from rest_framework import filters
from rest_framework import generics
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.filters import SearchFilter, OrderingFilter
from rest_framework.permissions import IsAuthenticated, BasePermission
from rest_framework.response import Response

from apps.user.permissions import PermissionsByRole
from apps.utils.pagination import CustomPagination
from apps.warehouse.models import Location
from apps.warehouse.serializers import (
    AssignedWarehouseSerializer, LocationSerializer, LocationCreateSerializer, LocationUpdateSerializer,
    LocationCapacitySerializer, LocationTypeSerializer, LocationInventorySerializer, 
    LocationInventoryDetailSerializer, LocationStockAlertResponseSerializer, 
    LocationInventoryTransferSerializer, SimpleLocationSerializer, TransferResponseSerializer, UserWarehouseAssignmentSerializer
)
from apps.warehouse_roles.models import WarehouseAssignment
from apps.warehouse_roles.permissions import (
    IsWarehouseEditor, IsWarehouseManager, IsWarehouseOperator,
    warehouse_permission_factory, 
)
from apps.user.permissions import IsSupervisorOrAdmin


class IsWarehouseEditorOrManagerOrAdmin(BasePermission):
    def has_permission(self, request, view):
        return (
            IsWarehouseEditor().has_permission(request, view)
            or IsWarehouseManager().has_permission(request, view)
            or warehouse_permission_factory('administrator')().has_permission(request, view)
        )

class LocationListCreateView(generics.ListCreateAPIView):
    """
    Vista para listar y crear ubicaciones con permisos basados en roles de warehouse
    """
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['type', 'is_active']
    search_fields = ['name', 'code', 'address']
    ordering_fields = ['name', 'code', 'type']
    ordering = ['name']
    pagination_class = CustomPagination

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return LocationCreateSerializer
        return LocationSerializer

    def get_queryset(self):
        return Location.objects.filter(is_active=True)

    # def get_permissions(self):
    #     """
    #     Asigna permisos diferentes según el método HTTP
    #     """
    #     if self.request.method == 'GET':
    #         # Para listar, cualquier usuario autenticado puede ver las ubicaciones
    #         # pero se filtrarán según sus permisos en el método get_queryset
    #         return []
    #     elif self.request.method == 'POST':
    #         # Para crear, se requieren permisos de editor, manager o admin global
    #         return [IsWarehouseEditor() | IsWarehouseManager() | 
    #                warehouse_permission_factory('administrator')()]
    #     return []

    def check_permissions(self, request):
        super().check_permissions(request)
        if not request.user.is_authenticated:
            raise PermissionDenied("Usuario no autenticado")

    def list(self, request, *args, **kwargs):
        """
        Lista las ubicaciones filtrando por las que el usuario tiene permisos
        """
        # Verificar si el usuario tiene permisos globales
        has_global_access = (
            hasattr(request.user, 'profile') and 
            (request.user.profile.is_supervisor or request.user.profile.is_administrator)
        )
        
        if has_global_access:
            # Usuarios con permisos globales ven todas las ubicaciones
            queryset = self.filter_queryset(self.get_queryset())
        else:
            # Usuarios sin permisos globales solo ven ubicaciones donde tienen roles
            from apps.warehouse_roles.models import WarehouseAssignment
            warehouse_ids = WarehouseAssignment.objects.filter(
                user=request.user,
                is_active=True
            ).values_list('warehouse_id', flat=True)
            
            queryset = self.filter_queryset(
                self.get_queryset().filter(id__in=warehouse_ids)
            )
        
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    def perform_create(self, serializer):
        """
        Crea una nueva ubicación y asigna el usuario actual como creador
        """
        serializer.save(created_by=self.request.user)


class LocationRetrieveUpdateDestroyView(generics.RetrieveUpdateDestroyAPIView):
    """
    Vista para recuperar, actualizar y eliminar ubicaciones
    con permisos basados en roles de warehouse
    """
    queryset = Location.objects.filter(is_active=True)

    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            return LocationUpdateSerializer
        return LocationSerializer

    def get_permissions(self):
        """
        Asigna permisos diferentes según el método HTTP
        """
        if self.request.method == 'GET':
            # Para ver detalles, cualquier usuario autenticado puede ver
            # pero se verificará acceso en el método retrieve
            return []
        elif self.request.method in ['PUT', 'PATCH']:
            # Para actualizar, se requieren permisos de editor, manager o admin global
            return [IsWarehouseEditorOrManagerOrAdmin()]
        elif self.request.method == 'DELETE':
            # Para eliminar, solo administradores globales
            return [warehouse_permission_factory('administrator')()]
        return []

    def check_permissions(self, request):
        super().check_permissions(request)
        if not request.user.is_authenticated:
            raise PermissionDenied("Usuario no autenticado")

    def retrieve(self, request, *args, **kwargs):
        """
        Recupera una ubicación específica verificando permisos
        """
        instance = self.get_object()
        
        # Verificar si el usuario tiene acceso global
        has_global_access = (
            hasattr(request.user, 'profile') and 
            (request.user.profile.is_supervisor or request.user.profile.is_administrator)
        )
        
        if not has_global_access:
            # Verificar si el usuario tiene permisos en esta ubicación específica
            from apps.warehouse_roles.models import WarehouseAssignment
            has_access = WarehouseAssignment.objects.filter(
                user=request.user,
                warehouse=instance,
                is_active=True
            ).exists()
            
            if not has_access:
                raise PermissionDenied("No tiene permisos para acceder a esta ubicación")
        
        serializer = self.get_serializer(instance)
        return Response(serializer.data)

    def perform_update(self, serializer):
        """
        Actualiza una ubicación y asigna el usuario actual como actualizador
        """
        serializer.save(updated_by=self.request.user)

    def perform_destroy(self, instance):
        """
        Realiza eliminación lógica (soft delete) de la ubicación
        """
        instance.is_active = False
        instance.updated_by = self.request.user
        instance.save()

class LocationCapacityReportView(generics.ListAPIView):
    """
    Vista para reportes de capacidad de ubicaciones
    """
    permission_classes = [PermissionsByRole]
    serializer_class = LocationCapacitySerializer

    def get_queryset(self):
        if not (self.request.user.profile.is_supervisor or 
                self.request.user.profile.is_administrator):
            raise PermissionDenied("No tiene permisos para ver reportes de capacidad")
        
        locations = Location.objects.filter(is_active=True)
        report_data = []
        for location in locations:
            current_stock = sum(item.quantity for item in location.inventory_items.all())
            report_data.append({
                'id': location.id,
                'name': location.name,
                'code': location.code,
                'type': location.type,
                'capacity': location.capacity or 0,
                'current_stock': current_stock,
                'capacity_usage': location.current_capacity_usage,
                'item_count': location.inventory_items.count()
            })
        return report_data

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


class LocationTypeReportView(generics.ListAPIView):
    """
    Vista para reportes por tipo de ubicación
    """
    permission_classes = [PermissionsByRole]
    serializer_class = LocationTypeSerializer

    def get_queryset(self):
        if not (self.request.user.profile.is_supervisor or 
                self.request.user.profile.is_administrator):
            raise PermissionDenied("No tiene permisos para ver reportes por tipo")
        
        return Location.objects.filter(is_active=True).values('type').annotate(
            count=Count('id'),
            total_capacity=Sum('capacity'),
            average_usage=Avg('capacity')
        )

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


class LocationInventoryListView(generics.ListAPIView):
    """
    Vista para obtener el inventario de todas las ubicaciones
    """
    permission_classes = [PermissionsByRole]
    serializer_class = LocationInventorySerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['type', 'is_active']
    search_fields = ['name', 'code']
    ordering_fields = ['name', 'code', 'type']
    ordering = ['name']
    pagination_class = CustomPagination

    def get_queryset(self):
        if not (self.request.user.profile.is_supervisor or 
                self.request.user.profile.is_administrator):
            raise PermissionDenied("No tiene permisos para ver el inventario completo")
        
        return Location.objects.filter(is_active=True)


class LocationInventoryDetailView(generics.RetrieveAPIView):
    """
    Vista para obtener el inventario detallado de una ubicación específica
    """
    permission_classes = [PermissionsByRole]
    serializer_class = LocationInventoryDetailSerializer
    queryset = Location.objects.filter(is_active=True)

    def retrieve(self, request, *args, **kwargs):
        profile = request.user.profile
        if not (profile.is_supervisor or profile.is_administrator or profile.is_editor):
            raise PermissionDenied("No tiene permisos para ver el inventario de ubicaciones")
        
        return super().retrieve(request, *args, **kwargs)


class LocationStockAlertsView(generics.RetrieveAPIView):
    """
    Vista para obtener alertas de stock de una ubicación específica
    """
    permission_classes = [PermissionsByRole]
    serializer_class = LocationStockAlertResponseSerializer
    queryset = Location.objects.filter(is_active=True)

    def retrieve(self, request, *args, **kwargs):
        if not (request.user.profile.is_supervisor or 
                request.user.profile.is_administrator):
            raise PermissionDenied("No tiene permisos para ver alertas de stock")
        
        location = self.get_object()
        
        # Obtener items con stock bajo
        low_stock = location.inventory_items.filter(quantity__lte=F('min_quantity'))
        
        # Obtener items con exceso de stock
        overstock = location.inventory_items.filter(quantity__gt=F('max_quantity'))
        
        # Obtener items que necesitan reorden
        need_reorder = location.inventory_items.filter(quantity__lte=F('min_quantity') * 1.2)
        
        # Importación diferida para evitar circularidad
        from apps.inventory.serializers import InventoryItemSerializer
        
        low_stock_serializer = InventoryItemSerializer(low_stock, many=True)
        overstock_serializer = InventoryItemSerializer(overstock, many=True)
        need_reorder_serializer = InventoryItemSerializer(need_reorder, many=True)
        
        response_data = {
            'location': {
                'id': location.id,
                'name': location.name,
                'code': location.code
            },
            'low_stock': {
                'count': low_stock.count(),
                'items': low_stock_serializer.data
            },
            'overstock': {
                'count': overstock.count(),
                'items': overstock_serializer.data
            },
            'need_reorder': {
                'count': need_reorder.count(),
                'items': need_reorder_serializer.data
            }
        }
        
        serializer = self.get_serializer(data=response_data)
        serializer.is_valid(raise_exception=True)
        
        return Response(serializer.data)


class LocationInventoryTransferView(generics.CreateAPIView):
    """
    Vista para transferir inventario entre ubicaciones
    """
    permission_classes = [PermissionsByRole]
    serializer_class = LocationInventoryTransferSerializer

    def create(self, request, *args, **kwargs):
        if not (request.user.profile.is_supervisor or 
                request.user.profile.is_administrator):
            raise PermissionDenied("No tiene permisos para transferir inventario")
        
        from_location = get_object_or_404(Location, pk=kwargs['pk'], is_active=True)
        
        # Validar los datos de entrada
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated_data = serializer.validated_data
        
        # Importación diferida para evitar circularidad
        from apps.product.models import Product
        from apps.inventory.models import InventoryItem, InventoryMovement
        from apps.inventory.types import MovementType
        
        product_id = validated_data['product_id']
        quantity = validated_data['quantity']
        to_location_id = validated_data['to_location_id']
        
        # Obtener ubicaciones y producto
        try:
            to_location = Location.objects.get(pk=to_location_id, is_active=True)
            product = Product.objects.get(pk=product_id, active=True)
        except (Location.DoesNotExist, Product.DoesNotExist):
            return Response(
                {'error': 'Ubicación o producto no encontrado'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Verificar que hay suficiente stock en la ubicación de origen
        try:
            from_inventory = InventoryItem.objects.get(
                product=product,
                location=from_location
            )
            
            if from_inventory.quantity < quantity:
                return Response(
                    {'error': f'Stock insuficiente. Disponible: {from_inventory.quantity}'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        except InventoryItem.DoesNotExist:
            return Response(
                {'error': 'El producto no existe en la ubicación de origen'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Realizar la transferencia
        try:
            # Remover de la ubicación de origen
            from_inventory.remove_quantity(quantity, request.user)
            
            # Agregar a la ubicación de destino
            to_inventory, created = InventoryItem.objects.get_or_create(
                product=product,
                location=to_location,
                defaults={
                    'quantity': 0,
                    'min_quantity': from_inventory.min_quantity,
                    'max_quantity': from_inventory.max_quantity
                }
            )
            to_inventory.add_quantity(quantity, request.user)
            
            # Registrar el movimiento
            movement = InventoryMovement.objects.create(
                product=product,
                from_location=from_location,
                to_location=to_location,
                movement_type=MovementType.TRANSFER,
                quantity=quantity,
                reference_number=f"TRF-{from_location.code}-{to_location.code}",
                notes=f"Transferencia entre ubicaciones",
                created_by=request.user
            )
            
            # Preparar respuesta
            response_data = {
                'message': 'Transferencia realizada exitosamente',
                'movement_id': movement.id,
                'from_stock': from_inventory.quantity,
                'to_stock': to_inventory.quantity
            }
            
            response_serializer = TransferResponseSerializer(data=response_data)
            response_serializer.is_valid(raise_exception=True)
            
            return Response(response_serializer.data, status=status.HTTP_200_OK)
            
        except Exception as e:
            return Response(
                {'error': f'Error durante la transferencia: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    """
    Vista para transferir inventario entre ubicaciones
    """
    permission_classes = [PermissionsByRole]
    
    def post(self, request, pk):
        if not request.user.is_authenticated or not hasattr(request.user, 'profile'):
            raise PermissionDenied("Usuario no autenticado o sin perfil")
        
        # Solo supervisores y administradores pueden transferir inventario
        if not (request.user.profile.is_supervisor or request.user.profile.is_administrator):
            raise PermissionDenied("No tiene permisos para transferir inventario")
        
        # Validar los datos de entrada con el serializer
        serializer = LocationInventoryTransferSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        # Importación diferida para evitar circularidad
        from apps.product.models import Product
        from apps.inventory.models import InventoryItem, InventoryMovement
        from apps.inventory.types import MovementType
        
        # Obtener datos validados
        validated_data = serializer.validated_data
        product_id = validated_data['product_id']
        quantity = validated_data['quantity']
        to_location_id = validated_data['to_location_id']
        
        # Obtener ubicaciones y producto
        try:
            from_location = Location.objects.get(pk=pk, is_active=True)
            to_location = Location.objects.get(pk=to_location_id, is_active=True)
            product = Product.objects.get(pk=product_id, active=True)
        except (Location.DoesNotExist, Product.DoesNotExist):
            return Response(
                {'error': 'Ubicación o producto no encontrado'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Verificar que hay suficiente stock en la ubicación de origen
        try:
            from_inventory = InventoryItem.objects.get(
                product=product,
                location=from_location
            )
            
            if from_inventory.quantity < quantity:
                return Response(
                    {'error': f'Stock insuficiente. Disponible: {from_inventory.quantity}'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        except InventoryItem.DoesNotExist:
            return Response(
                {'error': 'El producto no existe en la ubicación de origen'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Realizar la transferencia
        try:
            # Remover de la ubicación de origen
            from_inventory.remove_quantity(quantity, request.user)
            
            # Agregar a la ubicación de destino
            to_inventory, created = InventoryItem.objects.get_or_create(
                product=product,
                location=to_location,
                defaults={
                    'quantity': 0,
                    'min_quantity': from_inventory.min_quantity,
                    'max_quantity': from_inventory.max_quantity
                }
            )
            to_inventory.add_quantity(quantity, request.user)
            
            # Registrar el movimiento
            movement = InventoryMovement.objects.create(
                product=product,
                from_location=from_location,
                to_location=to_location,
                movement_type=MovementType.TRANSFER,
                quantity=quantity,
                reference_number=f"TRF-{from_location.code}-{to_location.code}",
                notes=f"Transferencia entre ubicaciones",
                created_by=request.user
            )
            
            # Preparar respuesta con serializer
            response_data = {
                'message': 'Transferencia realizada exitosamente',
                'movement_id': movement.id,
                'from_stock': from_inventory.quantity,
                'to_stock': to_inventory.quantity
            }
            
            response_serializer = TransferResponseSerializer(data=response_data)
            response_serializer.is_valid(raise_exception=True)
            
            return Response(response_serializer.data, status=status.HTTP_200_OK)
            
        except Exception as e:
            return Response(
                {'error': f'Error durante la transferencia: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
            


class UserWarehouseAssignmentListView(generics.ListAPIView):
    """
    Vista para listar usuarios con sus asignaciones a warehouses/locations
    """
    permission_classes = [IsSupervisorOrAdmin]
    serializer_class = UserWarehouseAssignmentSerializer
    pagination_class = CustomPagination
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['warehouse', 'is_active']  # ✅ Usar 'warehouse'
    search_fields = [
        'user__username', 
        'user__email', 
        'user__first_name', 
        'user__last_name',
        'warehouse__name',  # ✅ Usar 'warehouse'
        'role__name'
    ]
    ordering_fields = ['user__username', 'warehouse__name', 'assigned_date']  # ✅ Usar 'warehouse'
    ordering = ['user__username']

    def get_queryset(self):
        return WarehouseAssignment.objects.filter(
            is_active=True
        ).select_related('user', 'warehouse', 'role')  # ✅ Usar 'warehouse'


class MyAssignedWarehousesView(generics.ListAPIView):
    """
    Vista para obtener los warehouses/locations asignados al usuario actual
    """
    permission_classes = [IsAuthenticated]
    serializer_class = AssignedWarehouseSerializer

    def get_queryset(self):
        return WarehouseAssignment.objects.filter(
            user=self.request.user,
            is_active=True
        ).select_related('warehouse', 'role')

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True)
        
        primary_warehouse = None
        if queryset.count() == 1:
            primary_warehouse = queryset.first().warehouse
        
        return Response({
            'assigned_warehouses': serializer.data,
            'primary_warehouse': SimpleLocationSerializer(primary_warehouse).data if primary_warehouse else None,
            'total_assignments': queryset.count()
        })
        
