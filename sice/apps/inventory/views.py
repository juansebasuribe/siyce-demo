import csv
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import models
from django.db.models import F
from django.db.models import Q
from django_filters.rest_framework import DjangoFilterBackend
from django.utils.dateparse import parse_date
from django.utils import timezone
from django.shortcuts import get_object_or_404
from django.http import HttpResponse
from rest_framework import generics
from rest_framework import serializers
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.exceptions import PermissionDenied
from rest_framework.exceptions import ValidationError
from rest_framework.generics import GenericAPIView
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.filters import OrderingFilter
from rest_framework.filters import SearchFilter

from apps.user.permissions import IsSupervisorOrAdmin
from apps.user.permissions import PermissionsByRole
from apps.user.permissions import CanViewProductLocations
from apps.inventory.models import InventoryItem
from apps.inventory.models import InventoryMovement
from apps.inventory.models import StockAlert
from apps.inventory.repositories import InventoryItemRepository
from apps.inventory.repositories import InventoryMovementRepository
from apps.inventory.serializers import InventoryItemSerializer
from apps.inventory.serializers import InventoryMovementDetailSerializer
from apps.inventory.serializers import InventoryMovementSerializer
from apps.inventory.serializers import InventoryMovementListSerializer
from apps.inventory.serializers import InventoryProductLocationSerializer
from apps.inventory.serializers import StockAlertSerializer
from apps.utils.pagination import CustomPagination
from apps.utils.pagination import LargeResultsSetPagination
from apps.utils.pagination import SmallResultsSetPagination
from apps.warehouse.models import Location

class BaseInventoryAPIView(GenericAPIView):
    """
    Clase base para vistas de inventario con funcionalidades comunes
    """
    permission_classes = [PermissionsByRole]
    pagination_class = CustomPagination
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    
    def get_paginated_response(self, data):
        """Método helper para respuestas paginadas"""
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(data, self.request)
        
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return paginator.get_paginated_response(serializer.data)
        
        serializer = self.get_serializer(data, many=True)
        return Response(serializer.data)
    
    def get_serializer(self, *args, **kwargs):
        """Método para obtener el serializer apropiado"""
        raise NotImplementedError("Las subclases deben implementar get_serializer")


class InventoryItemList(generics.ListCreateAPIView):
    """
    Vista para listar y crear items de inventario
    Integrada con Repository Pattern
    """
    serializer_class = InventoryItemSerializer
    pagination_class = CustomPagination
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['location', 'product', 'active']
    search_fields = [
        'product__name', 'product__bar_code', 'location__name',
        'aisle', 'shelf', 'bin'
    ]
    ordering_fields = [
        'product__name', 'quantity', 'location__name', 
        'creation_date', 'update_date'
    ]
    ordering = ['location__name', 'product__name']
    
    def get_queryset(self):
        """
        Obtener queryset utilizando el Repository Pattern
        """
        if not self.request.user.is_authenticated:
            raise PermissionDenied("Usuario no autenticado")
            
        # Obtener queryset base del repository
        queryset = InventoryItemRepository.get_active_items()
        
        # Aplicar filtros adicionales usando el repository
        location_id = self.request.query_params.get('location_id')
        if location_id:
            queryset = InventoryItemRepository.get_items_by_location(location_id)
        
        # Filtrar por código de barras usando el repository
        bar_code = self.request.query_params.get('bar_code')
        if bar_code:
            queryset = InventoryItemRepository.get_by_bar_code(bar_code)
        
        # Filtrar por necesidades de reabastecimiento
        needs_restock = self.request.query_params.get('needs_restock')
        if needs_restock and needs_restock.lower() in ['true', '1']:
            queryset = InventoryItemRepository.get_items_needing_restock()
        
        # Filtrar por sobrestock
        overstock = self.request.query_params.get('overstock')
        if overstock and overstock.lower() in ['true', '1']:
            queryset = InventoryItemRepository.get_overstocked_items()

        out_of_stock = self.request.query_params.get('out_of_stock')
        if out_of_stock and out_of_stock.lower() in ['true', '1']:
            queryset = queryset.filter(quantity__lte=0)
            
        return queryset
    
    def get_serializer_context(self):
        """
        Agregar request al contexto del serializer
        """
        context = super().get_serializer_context()
        context['request'] = self.request
        return context
    
    def create(self, request, *args, **kwargs):
        """
        Sobrescribir create para usar el Repository Pattern
        """
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        try:
            # Usar el repository para crear el item
            inventory_item = self._create_inventory_item(serializer.validated_data)
            
            # Serializar la respuesta
            response_serializer = self.get_serializer(inventory_item)
            headers = self.get_success_headers(response_serializer.data)
            return Response(
                response_serializer.data, 
                status=status.HTTP_201_CREATED, 
                headers=headers
            )
            
        except ValidationError as e:
            return Response(
                {'detail': str(e)}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            return Response(
                {'detail': f'Error interno del servidor: {str(e)}'}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    def _create_inventory_item(self, validated_data):
        """
        Método helper para crear inventory item usando el repository
        """
        # Extraer datos necesarios (el serializer ya resolvió el bar_code a product)
        product = validated_data.get('product')
        location = validated_data.get('location')
        quantity = validated_data.get('quantity', 0)
        min_quantity = validated_data.get('min_quantity', 0)
        max_quantity = validated_data.get('max_quantity', 0)
        flooor = validated_data.get('floor', '')
        aisle = validated_data.get('aisle', '')
        shelf = validated_data.get('shelf', '')
        bin = validated_data.get('bin', '')
        columnn = validated_data.get('column', '')
        
        # Verificar que tenemos producto y ubicación
        if not product:
            raise ValidationError("No se pudo determinar el producto")
        if not location:
            raise ValidationError("La ubicación es requerida")
        
        # Verificar si ya existe un item para el mismo producto y ubicación
        existing_item = InventoryItemRepository.get_by_product_and_location(
            product.id, location.id
        )
        
        if existing_item:
            raise ValidationError(
                "Ya existe un item de inventario para este producto en la ubicación especificada"
            )
        
        # Crear el inventory item usando el repository
        inventory_item = InventoryItemRepository.create_inventory_item(
            user=self.request.user,
            product=product,
            location=location,
            quantity=quantity,
            min_quantity=min_quantity,
            max_quantity=max_quantity,
            flooor=flooor,
            aisle=aisle,
            shelf=shelf,
            bin=bin,
            columnn=columnn,
        )
        
        return inventory_item


class InventoryItemExport(APIView):
    """
    Exportar inventario completo en CSV (compatible con Excel)
    """
    permission_classes = [PermissionsByRole]

    def get_queryset(self):
        queryset = InventoryItemRepository.get_active_items().select_related('product', 'location')

        location_id = self.request.query_params.get('location')
        if location_id:
            queryset = queryset.filter(location_id=location_id)

        bar_code = self.request.query_params.get('product__bar_code')
        if bar_code:
            queryset = queryset.filter(product__bar_code=bar_code)

        needs_restock = self.request.query_params.get('needs_restock')
        if needs_restock and needs_restock.lower() in ['true', '1']:
            queryset = queryset.filter(quantity__lte=models.F('min_quantity'))

        overstock = self.request.query_params.get('overstock')
        if overstock and overstock.lower() in ['true', '1']:
            queryset = queryset.filter(quantity__gt=models.F('max_quantity')).exclude(max_quantity=0)

        return queryset

    def get(self, request):
        items = self.get_queryset()

        response = HttpResponse(content_type='text/csv; charset=utf-8')
        filename = f"inventario-{timezone.now().strftime('%Y-%m-%d')}.csv"
        response['Content-Disposition'] = f'attachment; filename="{filename}"'

        # BOM para Excel
        response.write('\ufeff')

        writer = csv.writer(response, delimiter=';')
        writer.writerow([
            'Producto',
            'Codigo de barras',
            'Ubicacion',
            'Codigo ubicacion',
            'Piso',
            'Pasillo',
            'Estante',
            'Fila',
            'Columna',
            'Cantidad',
            'Minimo',
            'Maximo',
            'Stock bajo',
            'Sobrestock',
            'Ultimo reabastecimiento',
            'Ultima actualizacion'
        ])

        for item in items:
            writer.writerow([
                item.product.name if item.product else '',
                item.product.bar_code if item.product else '',
                item.location.name if item.location else '',
                item.location.code if item.location else '',
                item.flooor or '',
                item.aisle or '',
                item.shelf or '',
                item.bin or '',
                item.columnn or '',
                item.quantity,
                item.min_quantity,
                item.max_quantity,
                'Si' if item.needs_restock else 'No',
                'Si' if item.overstock else 'No',
                item.last_restocked.strftime('%Y-%m-%d %H:%M') if item.last_restocked else '',
                item.update_date.strftime('%Y-%m-%d %H:%M') if item.update_date else ''
            ])

        return response


class InventoryItemDetail(APIView):
    """
    Vista para ver, actualizar y eliminar un item de inventario específico
    """
    permission_classes = [PermissionsByRole]
    
    def get_object(self, pk):
        """Obtener el objeto o devolver 404"""
        obj = get_object_or_404(
            InventoryItem.objects.select_related('product', 'location'), 
            pk=pk
        )
        self.check_object_permissions(self.request, obj)
        return obj
    
    def get(self, request, pk):
        """Obtener detalles de un item de inventario"""
        inventory_item = self.get_object(pk)
        serializer = InventoryItemSerializer(inventory_item)
        return Response(serializer.data)
    
    def put(self, request, pk):
        """Actualizar completamente un item de inventario"""
        inventory_item = self.get_object(pk)
        serializer = InventoryItemSerializer(
            inventory_item, 
            data=request.data
        )
        
        if serializer.is_valid():
            serializer.save(updated_by=request.user)
            return Response(serializer.data)
            
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def patch(self, request, pk):
        """Actualizar parcialmente un item de inventario"""
        inventory_item = self.get_object(pk)
        serializer = InventoryItemSerializer(
            inventory_item, 
            data=request.data,
            partial=True
        )
        
        if serializer.is_valid():
            serializer.save(updated_by=request.user)
            return Response(serializer.data)
            
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def delete(self, request, pk):
        """Eliminar (lógicamente) un item de inventario"""
        inventory_item = self.get_object(pk)
        inventory_item.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class InventoryItemUpdateQuantity(APIView):
    """
    Vista para actualizar la cantidad de un item de inventario
    """
    permission_classes = [PermissionsByRole]
    
    def get_object(self, pk):
        """Obtener el objeto o devolver 404"""
        obj = get_object_or_404(InventoryItem, pk=pk)
        self.check_object_permissions(self.request, obj)
        return obj
    
    def post(self, request, pk):
        """Actualizar la cantidad de un item"""
        inventory_item = self.get_object(pk)
        new_quantity = request.data.get('quantity')
        
        if new_quantity is None:
            return Response(
                {"error": "La cantidad es requerida"}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            inventory_item.update_quantity(new_quantity, request.user)
            serializer = InventoryItemSerializer(inventory_item)
            return Response(serializer.data)
        except ValidationError as e:
            return Response(
                {"error": str(e)}, 
                status=status.HTTP_400_BAD_REQUEST
            )


class InventoryItemLowStock(BaseInventoryAPIView):
    """
    Vista para obtener items con stock bajo
    """
    pagination_class = SmallResultsSetPagination
    
    def get_serializer(self, *args, **kwargs):
        return InventoryItemSerializer(*args, **kwargs)
    
    def get(self, request):
        """Obtener items con stock bajo"""
        low_stock_items = InventoryItem.objects.select_related('product', 'location').filter(
            quantity__lte=models.F('min_quantity')
        )
        return self.get_paginated_response(low_stock_items)


class InventoryItemOverstock(BaseInventoryAPIView):
    """
    Vista para obtener items con exceso de stock
    """
    pagination_class = SmallResultsSetPagination
    
    def get_serializer(self, *args, **kwargs):
        return InventoryItemSerializer(*args, **kwargs)
    
    def get(self, request):
        """Obtener items con exceso de stock"""
        overstock_items = InventoryItem.objects.select_related('product', 'location').filter(
            quantity__gt=models.F('max_quantity')
        ).exclude(max_quantity=0)
        
        return self.get_paginated_response(overstock_items)


class InventoryMovementList(BaseInventoryAPIView):
    """
    Vista para listar y crear movimientos de inventario usando bar_code
    """
    # Configuración de filtros
    filterset_fields = ['movement_type', 'barcode_scanned']
    search_fields = [
        'product__name', 'product__bar_code', 
        'reference_number', 'movement_code', 'notes',
        'from_location__code', 'to_location__code'
    ]
    ordering_fields = ['creation_date', 'update_date', 'quantity', 'movement_type', 'from_location__name']
    ordering = ['-creation_date']
    
    def get_queryset(self):
        """Obtener queryset para esta vista"""
        return InventoryMovementRepository.get_all_movements()
    
    def get_serializer_class(self):
        """Obtener la clase del serializer según el método"""
        if self.request.method == 'GET':
            return InventoryMovementListSerializer
        return InventoryMovementSerializer
    
    def get_serializer(self, *args, **kwargs):
        """Obtener el serializer apropiado según el método"""
        if self.request.method == 'GET':
            return InventoryMovementListSerializer(*args, **kwargs)
        return InventoryMovementSerializer(*args, **kwargs)
    
    def get_paginated_response(self, data):
        """Método helper para respuestas paginadas"""
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(data, self.request)
        
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return paginator.get_paginated_response(serializer.data)
        
        serializer = self.get_serializer(data, many=True)
        return Response(serializer.data)
    
    def get(self, request):
        """
        Listar todos los movimientos de inventario con filtros y paginación
        """
        try:
            # Obtener queryset base
            movements = InventoryMovementRepository.get_all_movements()

            # Filtro por rango de fechas (creation_date)
            date_from = request.query_params.get('date_from')
            date_to = request.query_params.get('date_to')
            if date_from:
                parsed_from = parse_date(date_from)
                if parsed_from:
                    movements = movements.filter(creation_date__date__gte=parsed_from)
            if date_to:
                parsed_to = parse_date(date_to)
                if parsed_to:
                    movements = movements.filter(creation_date__date__lte=parsed_to)
            
            # Aplicar filtros
            for backend in list(self.filter_backends):
                movements = backend().filter_queryset(self.request, movements, self)
            
            # Paginar respuesta
            return self.get_paginated_response(movements)
            
        except Exception as e:
            return Response(
                {'detail': f'Error al obtener movimientos: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    def post(self, request):
        """
        Crear un nuevo movimiento de inventario usando bar_code
        """
        try:
            serializer = InventoryMovementSerializer(
                data=request.data,
                context={'request': request}
            )
            
            if serializer.is_valid():
                movement = serializer.save()
                
                # Serializer para respuesta con datos completos
                response_serializer = InventoryMovementSerializer(movement)
                return Response(
                    response_serializer.data,
                    status=status.HTTP_201_CREATED
                )
            
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST
            )
            
        except DjangoValidationError as e:
            error_detail = e.message_dict if hasattr(e, 'message_dict') else {'detail': str(e)}
            return Response(
                error_detail,
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            return Response(
                {'detail': f'Error interno del servidor: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

class InventoryMovementDetail(BaseInventoryAPIView):
    """
    Vista para ver, actualizar y eliminar un movimiento específico por movement_code
    """
    
    def get_object(self, movement_code):
        """
        Obtener movimiento por movement_code
        """
        movement = InventoryMovementRepository.get_by_movement_code(movement_code)
        
        if not movement:
            raise NotFound(f"Movimiento con código {movement_code} no encontrado")
        
        self.check_object_permissions(self.request, movement)
        return movement
    
    def get_serializer(self, *args, **kwargs):
        """
        Obtener el serializer apropiado
        Puedes usar un serializer detallado si lo prefieres
        """
        return InventoryMovementSerializer(*args, **kwargs)
    
    def get(self, request, movement_code):
        """
        Obtener detalles de un movimiento específico por movement_code
        """
        try:
            movement = self.get_object(movement_code)
            serializer = self.get_serializer(movement)
            return Response(serializer.data)
            
        except NotFound as e:
            return Response(
                {'detail': str(e)},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response(
                {'detail': f'Error al obtener movimiento: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

class InventoryMovementByProduct(BaseInventoryAPIView):
    """
    Vista para obtener movimientos por código de barras del producto
    """
    pagination_class = LargeResultsSetPagination
    
    # Configuración de filtros específicos para esta vista
    filterset_fields = ['movement_type', 'barcode_scanned']
    search_fields = ['reference_number', 'movement_code', 'notes']
    ordering_fields = ['creation_date', 'update_date', 'quantity', 'movement_type', 'from_location__name']
    ordering = ['-creation_date']
    
    def get_serializer(self, *args, **kwargs):
        """
        Usar InventoryMovementListSerializer para listar (más eficiente)
        """
        return InventoryMovementListSerializer(*args, **kwargs)
    
    def get_queryset(self):
        """
        Obtener el queryset base para esta vista
        Este método es requerido por GenericAPIView para los filtros
        """
        code_bar = self.kwargs.get('code_bar')
        
        # Primero verificar si el producto existe
        from apps.product.models import Product
        try:
            product = Product.objects.get(bar_code=code_bar, active=True)
        except Product.DoesNotExist:
            # Retornar queryset vacío si el producto no existe
            return InventoryMovement.objects.none()
        
        # Obtener movimientos con relaciones optimizadas
        return InventoryMovement.objects.select_related(
            'product', 'from_location', 'to_location'
        ).filter(product=product, active=True)
    
    def get(self, request, code_bar):
        """Obtener movimientos por código de barras del producto"""
        try:
            # Verificar primero si el producto existe
            try:
                from apps.product.models import Product
                product = Product.objects.get(bar_code=code_bar, active=True)
            except Product.DoesNotExist:
                return Response(
                    {'detail': f'No existe un producto activo con el código de barras: {code_bar}'},
                    status=status.HTTP_404_NOT_FOUND
                )
            
            # Obtener movimientos usando el repository
            movements = InventoryMovementRepository.get_movements_by_product_barcode(code_bar)

            # Filtro por rango de fechas (creation_date)
            date_from = request.query_params.get('date_from')
            date_to = request.query_params.get('date_to')
            if date_from:
                parsed_from = parse_date(date_from)
                if parsed_from:
                    movements = movements.filter(creation_date__date__gte=parsed_from)
            if date_to:
                parsed_to = parse_date(date_to)
                if parsed_to:
                    movements = movements.filter(creation_date__date__lte=parsed_to)
            
            # Aplicar filtros si existen
            movements = self.filter_queryset(movements)
            
            # Paginar la respuesta
            return self.get_paginated_response(movements)
            
        except Exception as e:
            return Response(
                {'detail': f'Error al obtener movimientos: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class InventoryMovementByLocation(BaseInventoryAPIView):
    """
    Vista para obtener movimientos por código de ubicación usando repository
    """
    pagination_class = LargeResultsSetPagination
    
    filterset_fields = ['movement_type', 'barcode_scanned']
    search_fields = [
        'product__name', 'product__bar_code', 
        'reference_number', 'movement_code', 'notes'
    ]
    ordering_fields = ['creation_date', 'update_date', 'quantity', 'movement_type', 'from_location__name']
    ordering = ['-creation_date']
    
    def get_serializer(self, *args, **kwargs):
        return InventoryMovementListSerializer(*args, **kwargs)
    
    def get_queryset(self):
        """
        Obtener el queryset base para esta vista usando repository
        """
        code = self.kwargs.get('code')
        return InventoryMovementRepository.get_movements_by_location_code(code)
    
    def get(self, request, code):
        """Obtener movimientos por código de ubicación"""
        try:
            # Verificar primero si la ubicación existe
            try:
                Location.objects.get(code=code, active=True)
            except Location.DoesNotExist:
                return Response(
                    {'detail': f'No existe una ubicación activa con el código: {code}'},
                    status=status.HTTP_404_NOT_FOUND
                )
            
            # Obtener movimientos usando el repository
            movements = self.get_queryset()

            # Filtro por rango de fechas (creation_date)
            date_from = request.query_params.get('date_from')
            date_to = request.query_params.get('date_to')
            if date_from:
                parsed_from = parse_date(date_from)
                if parsed_from:
                    movements = movements.filter(creation_date__date__gte=parsed_from)
            if date_to:
                parsed_to = parse_date(date_to)
                if parsed_to:
                    movements = movements.filter(creation_date__date__lte=parsed_to)
            
            # Aplicar filtros
            movements = self.filter_queryset(movements)
            
            # Paginar la respuesta
            return self.get_paginated_response(movements)
            
        except Exception as e:
            return Response(
                {'detail': f'Error al obtener movimientos: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class StockAlertList(BaseInventoryAPIView):
    """
    Vista para listar y crear alertas de stock
    """
    filterset_fields = ['alert_type', 'is_resolved']
    search_fields = ['inventory_item__product__name', 'message']
    
    def get_serializer(self, *args, **kwargs):
        return StockAlertSerializer(*args, **kwargs)
    
    def get_queryset(self):
        """Obtener y filtrar queryset"""
        queryset = StockAlert.objects.select_related('inventory_item')
        
        # Filtrar por estado de resolución si se proporciona
        resolved = self.request.query_params.get('resolved')
        if resolved is not None:
            if resolved.lower() == 'true':
                queryset = queryset.filter(is_resolved=True)
            elif resolved.lower() == 'false':
                queryset = queryset.filter(is_resolved=False)
                
        # Aplicar filtros
        for backend in self.filter_backends:
            queryset = backend().filter_queryset(self.request, queryset, self)
            
        return queryset
    
    def get(self, request):
        """Obtener lista de alertas de stock"""
        queryset = self.get_queryset()
        return self.get_paginated_response(queryset)
    
    def post(self, request):
        """Crear una nueva alerta de stock"""
        serializer = StockAlertSerializer(data=request.data)
        
        if serializer.is_valid():
            serializer.save(created_by=request.user)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
            
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class StockAlertDetail(APIView):
    """
    Vista para ver, actualizar y eliminar una alerta de stock específica
    """
    permission_classes = [PermissionsByRole]
    
    def get_object(self, pk):
        """Obtener el objeto o devolver 404"""
        obj = get_object_or_404(
            StockAlert.objects.select_related('inventory_item'), 
            pk=pk
        )
        self.check_object_permissions(self.request, obj)
        return obj
    
    def get(self, request, pk):
        """Obtener detalles de una alerta de stock"""
        alert = self.get_object(pk)
        serializer = StockAlertSerializer(alert)
        return Response(serializer.data)
    
    def put(self, request, pk):
        """Actualizar completamente una alerta de stock"""
        alert = self.get_object(pk)
        serializer = StockAlertSerializer(
            alert, 
            data=request.data
        )
        
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
            
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def patch(self, request, pk):
        """Actualizar parcialmente una alerta de stock"""
        alert = self.get_object(pk)
        serializer = StockAlertSerializer(
            alert, 
            data=request.data,
            partial=True
        )
        
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
            
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def delete(self, request, pk):
        """Eliminar una alerta de stock"""
        alert = self.get_object(pk)
        alert.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class StockAlertResolve(APIView):
    """
    Vista para resolver una alerta de stock
    """
    permission_classes = [PermissionsByRole]
    
    def get_object(self, pk):
        """Obtener el objeto o devolver 404"""
        obj = get_object_or_404(StockAlert, pk=pk)
        self.check_object_permissions(self.request, obj)
        return obj
    
    def post(self, request, pk):
        """Resolver una alerta de stock"""
        alert = self.get_object(pk)
        alert.resolve(request.user)
        
        serializer = StockAlertSerializer(alert)
        return Response(serializer.data)


class StockAlertUnresolved(BaseInventoryAPIView):
    """
    Vista para obtener alertas no resueltas
    """
    pagination_class = SmallResultsSetPagination
    
    def get_serializer(self, *args, **kwargs):
        return StockAlertSerializer(*args, **kwargs)
    
    def get(self, request):
        """Obtener alertas no resueltas"""
        unresolved_alerts = StockAlert.objects.select_related('inventory_item').filter(
            is_resolved=False
        )
        
        return self.get_paginated_response(unresolved_alerts)
    
# En apps/inventory/views.py - agregar esta vista

class InventoryProductLocationView(BaseInventoryAPIView):
    """
    Vista para consultar la ubicación específica de productos en el inventario
    """
    permission_classes = [CanViewProductLocations]
    pagination_class = CustomPagination
    
    filterset_fields = ['location__code', 'aisle', 'shelf', 'bin']
    search_fields = [
        'product__name', 'product__bar_code', 
        'location__name', 'location__code',
        'aisle', 'shelf', 'bin'
    ]
    ordering_fields = ['product__name', 'location__name', 'flooor', 'aisle', 'shelf', 'bin', 'columnn', 'quantity']
    ordering = ['location__name', 'aisle', 'shelf', 'bin']
    
    def get_serializer_class(self):
        return InventoryProductLocationSerializer
    
    def get_queryset(self):
        """
        Obtener items de inventario activos con información de ubicación
        """
        return InventoryItem.objects.select_related(
            'product', 'location'
        ).filter(
            active=True
        ).order_by('location__name', 'flooor', 'aisle', 'shelf', 'bin', 'columnn')
    
    def get(self, request):
        """
        Consultar ubicaciones de productos en el inventario
        Permite filtrar por producto, ubicación, aisle, shelf, bin
        """
        try:
            queryset = self.get_queryset()
            
            # Aplicar filtros
            for backend in list(self.filter_backends):
                queryset = backend().filter_queryset(self.request, queryset, self)
            
            # Paginar
            paginator = self.pagination_class()
            page = paginator.paginate_queryset(queryset, request)
            
            if page is not None:
                serializer = InventoryProductLocationSerializer(page, many=True)
                return paginator.get_paginated_response(serializer.data)
            
            serializer = InventoryProductLocationSerializer(queryset, many=True)
            return Response(serializer.data)
            
        except Exception as e:
            return Response(
                {'detail': f'Error al consultar ubicaciones: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class InventoryProductLocationDetailView(BaseInventoryAPIView):
    """
    Vista para consultar la ubicación específica de un producto en particular
    """
    permission_classes = [CanViewProductLocations]
    def get_object(self, product_barcode, location_code=None):
        """
        Obtener ubicación específica de un producto
        """
        try:
            queryset = InventoryItem.objects.select_related(
                'product', 'location'
            ).filter(
                product__bar_code=product_barcode,
                active=True
            )
            
            if location_code:
                queryset = queryset.filter(location__code=location_code)
            
            return queryset
            
        except Exception as e:
            raise NotFound(f"Error al buscar ubicaciones: {str(e)}")
    
    def get(self, request, product_barcode, location_code=None):
        """
        Consultar ubicación específica de un producto
        """
        try:
            items = self.get_object(product_barcode, location_code)
            
            if not items.exists():
                if location_code:
                    message = f"No se encontró el producto {product_barcode} en la ubicación {location_code}"
                else:
                    message = f"No se encontraron ubicaciones para el producto {product_barcode}"
                
                return Response(
                    {'detail': message},
                    status=status.HTTP_404_NOT_FOUND
                )
            
            serializer = InventoryProductLocationSerializer(items, many=True)
            return Response(serializer.data)
            
        except NotFound as e:
            return Response(
                {'detail': str(e)},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response(
                {'detail': f'Error al consultar ubicación: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
