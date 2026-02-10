from django.db.models import Exists, F, OuterRef, Prefetch, Sum, ExpressionWrapper, FloatField
from django.db import transaction
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import NotFound
from rest_framework.exceptions import PermissionDenied
from rest_framework.exceptions import ValidationError
from rest_framework.filters import OrderingFilter
from rest_framework.filters import SearchFilter
from rest_framework.throttling import UserRateThrottle

from apps.inventory.models import InventoryItem

from apps.user.permissions import PermissionsByRole
from apps.product.models import Product
from apps.product.models import ProductImage
from apps.product.models import ProductProviderRelationship
from apps.product.serializers import ProductImageSerializer
from apps.product.serializers import ProductProviderRelationshipSerializer
from apps.product.serializers import ProductSerializer
from apps.product.serializers import ProductSimpleSerializer
from apps.product.serializers import ProviderProductSerializer
from apps.provider.models import Provider
from apps.utils.pagination import CustomPagination
from apps.warehouse_roles.models import WarehouseAssignment

class AdminProductPagination(CustomPagination):
    page_size = 25
    max_page_size = 10000

class ProductListSimple(APIView):
    permission_classes = [PermissionsByRole]
    throttle_classes = [UserRateThrottle]
    pagination_class = AdminProductPagination
    
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['category', 'active']
    search_fields = ['name', 'bar_code', 'description']
    ordering_fields = ['name', 'retail_price', 'creation_date']
    ordering = ['name']

    def get_serializer_class(self):
        """Determinar qué serializer usar basado en el rol del usuario"""
        if self.request.user.is_authenticated and hasattr(self.request.user, 'profile'):
            profile = self.request.user.profile
            if profile.is_supervisor or profile.is_administrator:
                return ProductSerializer
        return ProductSimpleSerializer

    def get_queryset(self):
        queryset = Product.objects.filter(active=True)
        
        # Mejorar con prefetch optimizado
        queryset = queryset.select_related(
            'category', 
            'provider'
        ).prefetch_related(
            Prefetch('additional_images', 
                    queryset=ProductImage.objects.filter(is_active=True).order_by('order')),
            Prefetch('provider_relationships',
                    queryset=ProductProviderRelationship.objects.select_related('provider'))
        )
        return queryset
    
    def _collect_stats(self, queryset):
        """
        Calcula métricas de inventario sobre el queryset filtrado.
        """
        total_units = queryset.aggregate(total_units=Sum('inventory_items__quantity'))['total_units'] or 0

        inventory_value_expr = ExpressionWrapper(
            F('inventory_items__quantity') * F('cost_price'),
            output_field=FloatField()
        )
        inventory_value = queryset.aggregate(inventory_value=Sum(inventory_value_expr))['inventory_value'] or 0

        low_stock = queryset.filter(has_low_stock=True).count()
        total_products = queryset.count()

        return {
            'total_products': total_products,
            'total_units': int(total_units),
            'low_stock': low_stock,
            'inventory_value': float(inventory_value)
        }

    def _annotate_stock_flags(self, queryset):
        inventory_qs = InventoryItem.objects.filter(product=OuterRef('pk'), active=True)
        return queryset.annotate(
            has_low_stock=Exists(inventory_qs.filter(quantity__lte=F('min_quantity'))),
            has_overstock=Exists(inventory_qs.filter(quantity__gt=F('max_quantity'), max_quantity__gt=0)),
            has_positive_stock=Exists(inventory_qs.filter(quantity__gt=0))
        )

    def _apply_stock_status_filter(self, queryset):
        status = self.request.query_params.get('stock_status')
        if status == 'low':
            return queryset.filter(has_low_stock=True)
        if status == 'over':
            return queryset.filter(has_overstock=True)
        if status == 'out':
            return queryset.filter(has_positive_stock=False)
        if status == 'normal':
            return queryset.filter(
                has_positive_stock=True,
                has_low_stock=False,
                has_overstock=False
            )
        return queryset


    def filter_queryset(self, queryset):
        for backend in self.filter_backends:
            queryset = backend().filter_queryset(self.request, queryset, self)
        return queryset

    def get(self, request):
        """
        Lista de productos activos con filtros opcionales
        """
        queryset = self.get_queryset()
        queryset = self.filter_queryset(queryset)
        
        queryset = self._annotate_stock_flags(queryset)
        queryset = self._apply_stock_status_filter(queryset)
        stats = self._collect_stats(queryset)

        
        # Paginar los resultados
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request)
        
        if page is not None:
            serializer_class = self.get_serializer_class()
            serializer = serializer_class(page, many=True, context={'request': request})
            response = paginator.get_paginated_response(serializer.data)
            response.data['stats'] = stats
            return response
        
        serializer_class = self.get_serializer_class()
        serializer = serializer_class(queryset, many=True, context={'request': request})
        response = Response(serializer.data)
        response.data['stats'] = stats
        return response

    def post(self, request):
        """
        Crear un nuevo producto
        """
        if not request.user.is_authenticated or not hasattr(request.user, 'profile'):
            raise PermissionDenied("Usuario no autenticado o sin perfil")
            
        if not request.user.profile.is_administrator:
            raise PermissionDenied("Solo el gerente puede crear productos")
        
        # Siempre usar el serializer completo para creación
        serializer = ProductSerializer(
            data=request.data, 
            context={'user': request.user, 'request': request}
        )
        
        if serializer.is_valid():
            product = serializer.save()
            
            # Devolver respuesta con el serializer apropiado según el rol
            response_serializer_class = self.get_serializer_class()
            response_serializer = response_serializer_class(product)
            return Response(response_serializer.data, status=status.HTTP_201_CREATED)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ProductListAssigned(APIView):
    permission_classes = [PermissionsByRole]
    throttle_classes = [UserRateThrottle]
    pagination_class = CustomPagination

    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['category', 'active']
    search_fields = ['name', 'bar_code', 'description']
    ordering_fields = ['name', 'retail_price', 'creation_date']
    ordering = ['name']

    def get_serializer_class(self):
        if self.request.user.is_authenticated and hasattr(self.request.user, 'profile'):
            profile = self.request.user.profile
            if profile.is_supervisor or profile.is_administrator:
                return ProductSerializer
        return ProductSimpleSerializer

    def _should_bypass_warehouse_filter(self):
        if not hasattr(self.request.user, 'profile'):
            return False

        profile = self.request.user.profile
        return (
            profile.is_administrator
            or profile.is_supervisor
            or profile.is_editor
            or profile.is_operator
        )

    def _get_assigned_warehouse_ids(self):
        assignments = WarehouseAssignment.objects.filter(
            user=self.request.user,
            role__role_type='warehouse_seller',
            is_active=True
        ).values_list('warehouse_id', flat=True)

        warehouse_id = self.request.query_params.get('warehouse')
        if warehouse_id:
            try:
                warehouse_id = int(warehouse_id)
            except ValueError:
                return []
            return [warehouse_id] if warehouse_id in assignments else []

        return list(assignments)

    def get_queryset(self):
        queryset = Product.objects.filter(active=True).select_related(
            'category',
            'provider'
        ).prefetch_related(
            Prefetch('additional_images',
                    queryset=ProductImage.objects.filter(is_active=True).order_by('order')),
            Prefetch('provider_relationships',
                    queryset=ProductProviderRelationship.objects.select_related('provider'))
        )

        if self._should_bypass_warehouse_filter():
            return queryset

        assigned_ids = self._get_assigned_warehouse_ids()
        if not assigned_ids:
            return queryset.none()

        return queryset.filter(
            inventory_items__location_id__in=assigned_ids,
            inventory_items__active=True
        ).distinct()

    def filter_queryset(self, queryset):
        for backend in self.filter_backends:
            queryset = backend().filter_queryset(self.request, queryset, self)
        return queryset

    def get(self, request):
        queryset = self.get_queryset()
        queryset = self.filter_queryset(queryset)

        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request)

        if page is not None:
            serializer_class = self.get_serializer_class()
            serializer = serializer_class(page, many=True, context={'request': request})
            return paginator.get_paginated_response(serializer.data)

        serializer_class = self.get_serializer_class()
        serializer = serializer_class(queryset, many=True, context={'request': request})
        return Response(serializer.data)
    
class ProductDetailSimpleByCode(APIView):
    permission_classes = [PermissionsByRole]
    throttle_classes = [UserRateThrottle]
    
    def get_object(self, bar_code):
        """
        Obtiene un producto activo por código de barras o lanza una excepción 404
        """
        try:
            return Product.objects.get(bar_code=bar_code, active=True)
        except Product.DoesNotExist:
            raise NotFound("Producto no encontrado o inactivo")
    
    def get_serializer_class(self):
        """Determinar qué serializer usar basado en el rol del usuario"""
        if self.request.user.is_authenticated and hasattr(self.request.user, 'profile'):
            profile = self.request.user.profile
            if profile.is_supervisor or profile.is_administrator:
                return ProductSerializer
        return ProductSimpleSerializer

    def get(self, request, bar_code):
        """
        Obtiene los detalles de un producto específico por código de barras
        """
        product = self.get_object(bar_code)
        serializer_class = self.get_serializer_class()
        serializer = serializer_class(product)
        return Response(serializer.data)

    def put(self, request, bar_code):
        """
        Actualiza un producto existente por código de barras
        """
        # Verificar permisos
        if not (request.user.profile.is_administrator or request.user.profile.is_seller_executive):
            raise PermissionDenied("No tiene permisos para actualizar productos")
            
        product = self.get_object(bar_code)
        
        # Siempre usar el serializer completo para validación en operaciones de escritura
        serializer = ProductSerializer(
            product, 
            data=request.data, 
            context={'user': request.user, 'request': request}
        )
        
        if serializer.is_valid():
            serializer.save()
            
            # Devolver respuesta con el serializer apropiado según el rol
            response_serializer_class = self.get_serializer_class()
            response_serializer = response_serializer_class(product)
            return Response(response_serializer.data)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def patch(self, request, bar_code):
        """
        Actualización parcial de un producto por código de barras
        """
        # Verificar permisos
        if not (request.user.profile.is_administrator or request.user.profile.is_seller_executive):
            raise PermissionDenied("No tiene permisos para actualizar productos")
            
        product = self.get_object(bar_code)
        
        # Siempre usar el serializer completo para validación en operaciones de escritura
        serializer = ProductSerializer(
            product, 
            data=request.data, 
            partial=True,
            context={'user': request.user, 'request': request}
        )
        
        if serializer.is_valid():
            serializer.save()
            
            # Devolver respuesta con el serializer apropiado según el rol
            response_serializer_class = self.get_serializer_class()
            response_serializer = response_serializer_class(product)
            return Response(response_serializer.data)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, bar_code):
        """
        Eliminación lógica (soft delete) de un producto por código de barras
        """
        # Verificar permisos
        if not (request.user.profile.is_supervisor or 
                request.user.profile.is_administrator):
            raise PermissionDenied("No tiene permisos para eliminar productos")
            
        product = self.get_object(bar_code)
        
        # Verificar si el producto tiene inventario antes de eliminar
        if product.total_stock > 0:
            return Response(
                {"error": "No se puede eliminar el producto porque tiene stock en inventario"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Eliminación lógica
        product.active = False
        product.updated_by = request.user
        product.save()
        
        return Response(
            {"message": "Producto eliminado correctamente"},
            status=status.HTTP_204_NO_CONTENT
        )
    
class ProductList(APIView):
    permission_classes = [PermissionsByRole]
    pagination_class = CustomPagination
    
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['category', 'active']
    search_fields = ['name', 'bar_code', 'description']
    ordering_fields = ['name', 'retail_price', 'creation_date']
    ordering = ['name']

    def filter_queryset(self, queryset):
        for backend in self.filter_backends:
            queryset = backend().filter_queryset(self.request, queryset, self)
        return queryset

    def get(self, request):
        if not request.user.is_authenticated or not hasattr(request.user, 'profile'):
            raise PermissionDenied("Usuario no autenticado o sin perfil")
        
        queryset = Product.objects.filter(active=True)
        queryset = self.filter_queryset(queryset)
        
        serializer = ProductSerializer(queryset, many=True)
        return Response(serializer.data)

    def post(self, request):
        if not request.user.profile.is_administrator:
            raise PermissionDenied("Solo el gerente puede crear productos")
        
        # Pasar el usuario y la request al contexto del serializer
        serializer = ProductSerializer(
            data=request.data, 
            context={'user': request.user, 'request': request}
        )
        
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class ProductActivate(APIView):
    permission_classes = [PermissionsByRole]
    throttle_classes = [UserRateThrottle]
    
    def get_object(self, bar_code):
        """
        Obtiene un producto por código de barras (activo o inactivo)
        """
        try:
            return Product.objects.get(bar_code=bar_code)
        except Product.DoesNotExist:
            raise NotFound("Producto no encontrado")

    def post(self, request, bar_code):
        """
        Endpoint para activar/restaurar un producto previamente desactivado
        """
        # Verificar permisos específicos para activación
        if not (request.user.profile.is_supervisor or 
                request.user.profile.is_administrator):
            raise PermissionDenied("No tiene permisos para activar productos")
            
        product = self.get_object(bar_code)
        
        # Verificar si ya está activo
        if product.active:
            return Response(
                {'message': 'El producto ya está activo'},
                status=status.HTTP_200_OK
            )
        
        # Verificar si la categoría del producto está activa
        if product.category and not product.category.active:
            return Response(
                {'error': 'No se puede activar el producto porque su categoría está inactiva'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Activar el producto y registrar quién realiza la activación
        product.updated_by = request.user
        product.active = True
        product.save()
        
        # Determinar el serializer apropiado según el rol
        if request.user.profile.is_supervisor or request.user.profile.is_administrator:
            serializer_class = ProductSerializer
        else:
            serializer_class = ProductSimpleSerializer
        
        serializer = serializer_class(product)
        
        return Response({
            'message': 'Producto activado exitosamente',
            'product': serializer.data
        }, status=status.HTTP_200_OK)
        
class ProductInactiveList(APIView):
    permission_classes = [PermissionsByRole]
    pagination_class = CustomPagination
    
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['category']  # Filtrar por categoría
    search_fields = ['name', 'bar_code', 'description']
    ordering_fields = ['name', 'retail_price', 'creation_date', 'update_date']
    ordering = ['-update_date']  # Ordenar por fecha de actualización (más recientes primero)

    def get_serializer_class(self):
        """Determinar qué serializer usar basado en el rol del usuario"""
        if self.request.user.is_authenticated and hasattr(self.request.user, 'profile'):
            profile = self.request.user.profile
            if profile.is_supervisor or profile.is_administrator:
                return ProductSerializer
        return ProductSimpleSerializer

    def filter_queryset(self, queryset):
        for backend in self.filter_backends:
            queryset = backend().filter_queryset(self.request, queryset, self)
        return queryset

    def get(self, request):
        """
        Lista de productos inactivos (eliminados lógicamente)
        Solo accesible para supervisores y administradores
        """
        # Verificar permisos específicos para ver inactivos
        if not (request.user.profile.is_supervisor or 
                request.user.profile.is_administrator):
            raise PermissionDenied("No tiene permisos para ver productos inactivos")
        
        # Solo productos con active=False (eliminados lógicamente)
        queryset = Product.objects.filter(active=False)\
            .select_related('category')\
            .prefetch_related('provider_relationships__provider', 'additional_images')
        
        # Aplicar filtros, búsqueda y ordenamiento
        queryset = self.filter_queryset(queryset)
        
        # Paginar los resultados
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request)
        
        if page is not None:
            serializer_class = self.get_serializer_class()
            serializer = serializer_class(page, many=True)
            return paginator.get_paginated_response(serializer.data)
        
        # Si no hay paginación, devolver todos los resultados
        serializer_class = self.get_serializer_class()
        serializer = serializer_class(queryset, many=True)
        return Response(serializer.data)

class ProductProviderRelationshipView(APIView):
    permission_classes = [PermissionsByRole]
    throttle_classes = [UserRateThrottle]
    
    def get_product(self, bar_code):
        """Obtiene un producto activo por código de barras o lanza 404"""
        return get_object_or_404(Product, bar_code=bar_code, active=True)
    
    def get(self, request, bar_code):  # Añadir bar_code como parámetro
        """Obtener todas las relaciones proveedor-producto para un producto específico"""
        product = self.get_product(bar_code)
        
        # Optimizar consulta con select_related
        relationships = product.provider_relationships.select_related(
            'provider'
        ).all()
        
        serializer = ProductProviderRelationshipSerializer(relationships, many=True)
        return Response(serializer.data)
    
    def post(self, request, bar_code):  # Añadir bar_code como parámetro
        """Añadir un nuevo proveedor a un producto"""
        # Verificar permisos
        if not (request.user.profile.is_editor or 
                request.user.profile.is_supervisor or 
                request.user.profile.is_administrator):
            raise PermissionDenied("No tiene permisos para gestionar proveedores de productos")
        
        product = self.get_product(bar_code)
        
        # Validar que el proveedor esté activo
        provider_id = request.data.get('provider')
        try:
            provider = Provider.objects.get(pk=provider_id, active=True)
        except Provider.DoesNotExist:
            raise NotFound("Proveedor no encontrado o inactivo")
        
        # Validar que no exista ya la relación
        if product.provider_relationships.filter(provider=provider).exists():
            return Response(
                {'error': 'Este proveedor ya está asociado al producto'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Crear la relación
        try:
            relationship = product.add_provider(
                provider=provider,
                cost_price=request.data.get('cost_price'),
                lead_time=request.data.get('lead_time', 0),
                minimum_order_quantity=request.data.get('minimum_order_quantity', 1),
                is_primary=request.data.get('is_primary', False)
            )
            
            serializer = ProductProviderRelationshipSerializer(relationship)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
            
        except (ValueError, ValidationError) as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    def delete(self, request, bar_code, provider_id):  # Añadir ambos parámetros
        """Eliminar una relación producto-proveedor"""
        # Verificar permisos
        if not (request.user.profile.is_editor or 
                request.user.profile.is_supervisor or 
                request.user.profile.is_administrator):
            raise PermissionDenied("No tiene permisos para gestionar proveedores de productos")
        
        product = self.get_product(bar_code)
        
        try:
            relationship = product.provider_relationships.get(provider_id=provider_id)
            
            # No permitir eliminar el proveedor principal si es el único
            if relationship.is_primary and product.provider_relationships.count() == 1:
                return Response(
                    {'error': 'No se puede eliminar el único proveedor principal del producto'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            relationship.delete()
            return Response(
                {'message': 'Relación producto-proveedor eliminada correctamente'},
                status=status.HTTP_204_NO_CONTENT
            )
            
        except ProductProviderRelationship.DoesNotExist:
            raise NotFound("Relación producto-proveedor no encontrada")

class SetPrimaryProvider(APIView):
    permission_classes = [PermissionsByRole]
    throttle_classes = [UserRateThrottle]

    def post(self, request, bar_code, provider_id):
        """Establecer un proveedor como principal para un producto"""
        # Verificar permisos
        if not (request.user.profile.is_editor or 
                request.user.profile.is_supervisor or 
                request.user.profile.is_administrator):
            raise PermissionDenied("No tiene permisos para gestionar proveedores de productos")
        
        try:
            product = Product.objects.get(bar_code=bar_code, active=True)
            relationship = product.provider_relationships.get(provider_id=provider_id)
            
            # Usar transacción atómica para evitar inconsistencias
            with transaction.atomic():
                # Quitar el flag de principal de otros proveedores
                product.provider_relationships.exclude(provider_id=provider_id).update(is_primary=False)
                
                # Establecer este proveedor como principal
                relationship.is_primary = True
                relationship.save()
            
            serializer = ProductProviderRelationshipSerializer(relationship)
            return Response(serializer.data, status=status.HTTP_200_OK)
            
        except Product.DoesNotExist:
            raise NotFound("Producto no encontrado")
        except ProductProviderRelationship.DoesNotExist:
            raise NotFound("Relación producto-proveedor no encontrada")

class ProviderProductsView(APIView):
    permission_classes = [PermissionsByRole]
    throttle_classes = [UserRateThrottle]
    pagination_class = CustomPagination
    
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['category', 'active']
    search_fields = ['name', 'bar_code', 'description']
    ordering_fields = ['name', 'retail_price', 'creation_date']
    ordering = ['name']

    def filter_queryset(self, queryset):
        for backend in self.filter_backends:
            queryset = backend().filter_queryset(self.request, queryset, self)
        return queryset
    
    def get(self, request, provider_id):
        """
        Obtener todos los productos asociados a un proveedor específico
        """
        # Verificar que el proveedor existe y está activo
        try:
            provider = Provider.objects.get(pk=provider_id, active=True)
        except Provider.DoesNotExist:
            raise NotFound("Proveedor no encontrado o inactivo")
        
        # Obtener los productos del proveedor con optimización de consultas
        queryset = Product.objects.filter(
            provider_relationships__provider=provider,
            active=True
        ).select_related('category').prefetch_related(
            'provider_relationships__provider'
        ).distinct()
        
        # Aplicar filtros, búsqueda y ordenamiento
        queryset = self.filter_queryset(queryset)
        
        # Paginar los resultados
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request)
        
        if page is not None:
            serializer = ProviderProductSerializer(page, many=True)
            return paginator.get_paginated_response(serializer.data)
        
        serializer = ProviderProductSerializer(queryset, many=True)
        return Response(serializer.data)
    
class ProductImagesView(APIView):
    """
    Vista para gestionar imágenes adicionales de productos
    """
    permission_classes = [PermissionsByRole]
    throttle_classes = [UserRateThrottle]
    
    def get_product(self, bar_code):
        """Obtiene un producto activo por código de barras o lanza 404"""
        return get_object_or_404(Product, bar_code=bar_code, active=True)
    
    def get(self, request, bar_code):
        """Obtener todas las imágenes adicionales de un producto"""
        product = self.get_product(bar_code)
        images = product.additional_images.filter(is_active=True).order_by('order')
        serializer = ProductImageSerializer(images, many=True)
        return Response(serializer.data)
    
    def post(self, request, bar_code):
        if not (request.user.profile.is_editor or 
                request.user.profile.is_supervisor or 
                request.user.profile.is_administrator):
            raise PermissionDenied("No tiene permisos para agregar imágenes")
        
        product = self.get_product(bar_code)
        
        # Pasar el producto en el contexto del serializador
        serializer = ProductImageSerializer(
            data=request.data, 
            context={'product': product, 'request': request}
        )
        
        if serializer.is_valid():
            # No necesitamos pasar product=product ya que el serializador lo toma del contexto
            image = serializer.save()
            return Response(ProductImageSerializer(image, context={'request': request}).data, 
                          status=status.HTTP_201_CREATED)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class ProductImageDetailView(APIView):
    """
    Vista para gestionar una imagen específica de producto
    """
    permission_classes = [PermissionsByRole]
    throttle_classes = [UserRateThrottle]
    
    def get_image(self, bar_code, image_id):
        """Obtiene una imagen específica de un producto o lanza 404"""
        product = get_object_or_404(Product, bar_code=bar_code, active=True)
        return get_object_or_404(product.additional_images, id=image_id)
    
    def get(self, request, bar_code, image_id):
        """Obtener detalles de una imagen específica"""
        image = self.get_image(bar_code, image_id)
        serializer = ProductImageSerializer(image)
        return Response(serializer.data)
    
    def put(self, request, bar_code, image_id):
        if not (request.user.profile.is_editor or 
                request.user.profile.is_supervisor or 
                request.user.profile.is_administrator):
            raise PermissionDenied("No tiene permisos para editar imágenes")
        
        image = self.get_image(bar_code, image_id)
        serializer = ProductImageSerializer(
            image, 
            data=request.data, 
            partial=True,
            context={'request': request}  # Pasar request para URLs absolutas
        )
        
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def delete(self, request, bar_code, image_id):
        """Eliminar una imagen"""
        # Verificar permisos
        if not (request.user.profile.is_supervisor or 
                request.user.profile.is_administrator):
            raise PermissionDenied("No tiene permisos para eliminar imágenes")
        
        image = self.get_image(bar_code, image_id)
        image.delete()
        
        return Response(
            {"message": "Imagen eliminada correctamente"},
            status=status.HTTP_204_NO_CONTENT
        )
