from django.db.models import Q
from django.db.models import Prefetch
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.filters import OrderingFilter
from rest_framework.filters import SearchFilter
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.category.models import Category
from apps.category.serializers import CategorySerializer
from apps.category.serializers import CategoryTreeSerializer
from apps.category.serializers import InactiveCategorySerializer
from apps.user.permissions import PermissionsByRole
from apps.utils.pagination import CustomPagination


class CategoryList(APIView):
    permission_classes = [PermissionsByRole]
    throttle_classes = [UserRateThrottle]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    search_fields = ['name', 'description']
    ordering_fields = ['name', 'order', 'creation_date']
    ordering = ['order', 'name']
    pagination_class = CustomPagination

    def filter_queryset(self, queryset):
        for backend in self.filter_backends:
            queryset = backend().filter_queryset(self.request, queryset, self)
        return queryset

    def get(self, request):
        """
        Lista de categorías activas con filtros opcionales
        """
        
        queryset = Category.objects.filter(active=True).prefetch_related('subcategories')
        
        # Filtrar por categoría padre si se proporciona
        parent_id = request.query_params.get('parent_id', None)
        if parent_id is not None:
            if parent_id == 'null':
                queryset = queryset.filter(parent__isnull=True)
            else:
                queryset = queryset.filter(parent_id=parent_id)
        
        # Filtrar solo categorías raíz
        only_roots = request.query_params.get('only_roots', None)
        if only_roots and only_roots.lower() == 'true':
            queryset = queryset.filter(parent__isnull=True)
            
        # Aplicar filtros, búsqueda y ordenamiento
        queryset = self.filter_queryset(queryset)
        
        # Paginar los resultados
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request)
        
        if page is not None:
            serializer = CategorySerializer(page, many=True)
            return paginator.get_paginated_response(serializer.data)
        
        # Si no hay paginación, devolver todos los resultados
        serializer = CategorySerializer(queryset, many=True)
        return Response(serializer.data)

    def post(self, request):
        """
        Crear una nueva categoría
        """
        
        serializer = CategorySerializer(
            data=request.data, 
            context={'user': request.user, 'request': request}
        )
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class CategoryDetail(APIView):
    permission_classes = [PermissionsByRole]
    throttle_classes = [UserRateThrottle]
    
    def get_object(self, pk):
        try:
            return Category.objects.get(pk=pk, active=True)
        except Category.DoesNotExist:
            raise NotFound("Categoría no encontrada")

    def get(self, request, pk):
        """
        Obtiene los detalles de una categoría específica
        """
        category = self.get_object(pk)
        serializer = CategorySerializer(category)
        return Response(serializer.data)

    def put(self, request, pk):
        """
        Actualiza una categoría existente
        """
        
        category = self.get_object(pk)
        serializer = CategorySerializer(
            category, 
            data=request.data, 
            context={'user': request.user, 'request': request}
        )
        
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def patch(self, request, pk):
        """
        Actualización parcial de una categoría
        """
        category = self.get_object(pk)
        
        serializer = CategorySerializer(
            category,
            data=request.data,
            partial=True,  # Permitir actualización parcial
            context={'user': request.user, 'request': request}
        )
        
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        """
        Eliminación lógica (soft delete) de una categoría
        """
        category = self.get_object(pk)
        if category.subcategories.filter(active=True).exists():
            return Response(
                {"error": "No se puede eliminar la categoría porque tiene subcategorías activas"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Verificar si la categoría tiene productos asociados
        if hasattr(category, 'products') and category.products.filter(active=True).exists():
            return Response(
                {"error": "No se puede eliminar la categoría porque tiene productos asociados"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Eliminación lógica
        category.active = False
        category.updated_by = request.user
        category.save()
        
        return Response(
            {"message": "Categoría eliminada correctamente"},
            status=status.HTTP_204_NO_CONTENT
        )


class CategoryRestore(APIView):
    permission_classes = [PermissionsByRole]
    throttle_classes = [UserRateThrottle]
    
    def get_object(self, pk):
        """
        Obtiene una categoría por ID incluso si está inactiva
        """
        try:
            return Category.objects.get(pk=pk, active=False)
        except Category.DoesNotExist:
            raise NotFound("Categoría no encontrada")

    def post(self, request, pk):
        """
        Restaurar una categoría previamente eliminada (soft delete)
        """
        # Verificar permisos específicos para activación
        
        category = self.get_object(pk)
        
        if category.parent and not category.parent.active:
            return Response(
                {"error": "No se puede restaurar la categoría porque su categoría padre está inactiva"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Restaurar la categoría
        category.active = True
        category.updated_by = request.user
        category.save()
        
        serializer = CategorySerializer(category)
        return Response({
            "message": "Categoría restaurada correctamente",
            "category": serializer.data
        }, status=status.HTTP_200_OK)
        

class CategoryInactiveList(APIView):
    permission_classes = [PermissionsByRole]
    throttle_classes = [UserRateThrottle]
    pagination_class = CustomPagination
    
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['parent']
    search_fields = ['name', 'description']
    ordering_fields = ['name', 'order', 'creation_date', 'update_date']
    ordering = ['-creation_date']  # Ordenar por fecha de creación (más recientes primero)

    def filter_queryset(self, queryset):
        for backend in self.filter_backends:
            queryset = backend().filter_queryset(self.request, queryset, self)
        return queryset

    def get(self, request):
        """
        Lista de categorías inactivas (eliminadas lógicamente)
        """
        queryset = Category.objects.filter(active=False)\
            .select_related('updated_by', 'parent')\
            .prefetch_related('subcategories')
        
        # Filtrar por categoría padre si se proporciona
        parent_id = request.query_params.get('parent')
        if parent_id:
            if parent_id == 'null':
                queryset = queryset.filter(parent__isnull=True)
            else:
                queryset = queryset.filter(parent_id=parent_id)
        
        # Aplicar filtros, búsqueda y ordenamiento
        queryset = self.filter_queryset(queryset)
        
        # Paginar los resultados
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request)
        
        if page is not None:
            # Usar InactiveCategorySerializer para categorías inactivas
            serializer = InactiveCategorySerializer(page, many=True)
            return paginator.get_paginated_response(serializer.data)
        
        # Si no hay paginación, devolver todos los resultados
        serializer = InactiveCategorySerializer(queryset, many=True)
        return Response(serializer.data)
    
            
class CategoryTree(APIView):
    permission_classes = [PermissionsByRole]
    throttle_classes = [UserRateThrottle]
    
    def get_queryset(self, max_depth=3):
        """
        Construye el queryset optimizado para el árbol de categorías
        con control de profundidad máxima
        """
        # Obtener categorías raíz
        queryset = Category.objects.filter(
            active=True, 
            parent__isnull=True
        ).order_by('order', 'name')
        
        # Precargar relaciones según la profundidad máxima
        if max_depth >= 1:
            # Precargar subcategorías de nivel 1
            subcategories_l1 = Category.objects.filter(active=True)
            queryset = queryset.prefetch_related(
                Prefetch('subcategories', queryset=subcategories_l1)
            )
            
            if max_depth >= 2:
                # Precargar subcategorías de nivel 2
                subcategories_l2 = Category.objects.filter(active=True)
                queryset = queryset.prefetch_related(
                    Prefetch('subcategories__subcategories', queryset=subcategories_l2)
                )
                
                if max_depth >= 3:
                    # Precargar subcategorías de nivel 3
                    subcategories_l3 = Category.objects.filter(active=True)
                    queryset = queryset.prefetch_related(
                        Prefetch('subcategories__subcategories__subcategories', queryset=subcategories_l3)
                    )
        
        return queryset
 
    def get(self, request):
        """
        Endpoint para obtener todas las categorías en forma de árbol jerárquico
        con control de profundidad máxima
        """
        try:
            # Obtener parámetro de profundidad máxima (valor por defecto: 3)
            max_depth = int(request.query_params.get('max_depth', 3))
            # Limitar la profundidad máxima por razones de rendimiento
            max_depth = min(max_depth, 5)
        except ValueError:
            max_depth = 3
        
        # Obtener categorías con la profundidad especificada
        root_categories = self.get_queryset(max_depth)
        
        # Serializar con el contexto de profundidad máxima
        serializer = CategoryTreeSerializer(
            root_categories, 
            many=True,
            context={'max_depth': max_depth, 'current_depth': 0}
        )
        
        return Response(serializer.data)


class CategorySubcategories(APIView):
    permission_classes = [PermissionsByRole]
    throttle_classes = [UserRateThrottle]
    pagination_class = CustomPagination
    
    def get_object(self, pk):
        """
        Obtiene una categoría activa por ID o lanza una excepción 404
        """
        try:
            return Category.objects.get(pk=pk, active=True)
        except Category.DoesNotExist:
            raise NotFound("Categoría no encontrada o inactiva")

    def get(self, request, pk):
        """
        Endpoint para obtener las subcategorías de una categoría específica
        """
        category = self.get_object(pk)
        
        # Obtener subcategorías directas (primer nivel)
        subcategories = category.subcategories.filter(active=True)\
            .prefetch_related('subcategories')  # Precargar subcategorías de segundo nivel
        
        # Paginar los resultados
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(subcategories, request)
        
        if page is not None:
            serializer = CategoryTreeSerializer(page, many=True)
            return paginator.get_paginated_response(serializer.data)
        
        serializer = CategoryTreeSerializer(subcategories, many=True)
        return Response(serializer.data)
