from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.exceptions import PermissionDenied
from rest_framework.exceptions import ValidationError
from rest_framework.filters import OrderingFilter
from rest_framework.filters import SearchFilter
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.provider.models import Provider
from apps.provider.serializers import SerializerProvider
from apps.user.permissions import IsSupervisor
from apps.utils.pagination import CustomPagination


class ProviderList(APIView):
    permission_classes = [IsSupervisor]
    throttle_classes = [UserRateThrottle]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['identification_type', 'rating']
    search_fields = ['name', 'identification_number', 'contact', 'email', 'rating']
    ordering_fields = ['name', 'rating', 'creation_date']
    ordering = ['name']
    pagination_class = CustomPagination

    def filter_queryset(self, queryset):
        for backend in self.filter_backends:
            queryset = backend().filter_queryset(self.request, queryset, self)
        return queryset

    def get(self, request):
        # Verificar permisos específicos para GET
        if not request.user.is_authenticated or not hasattr(request.user, 'profile'):
            raise PermissionDenied("Usuario no autenticado o sin perfil")
        queryset = Provider.objects.filter(active=True)
        
        # Aplicar filtro de rating mínimo
        minimum_rating = request.query_params.get('minimum_rating')
        if minimum_rating:
            try:
                queryset = queryset.filter(rating__gte=int(minimum_rating))
            except ValueError:
                pass
        
        # Aplicar filtros, búsqueda y ordenamiento
        queryset = self.filter_queryset(queryset)
        
        # Paginar los resultados
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request)
        
        if page is not None:
            serializer = SerializerProvider(page, many=True)
            return paginator.get_paginated_response(serializer.data)
        
        # Si no hay paginación, devolver todos los resultados       
        serializer = SerializerProvider(queryset, many=True)
        return Response(serializer.data)

    def post(self, request):
        # El permiso PermissionsByRole ya controla los métodos por rol, pero por si acaso verificamos también aquí
        if not (request.user.profile.is_editor or request.user.profile.is_supervisor or request.user.profile.is_administrator):
            raise PermissionDenied("No tiene permisos para crear categorías")
        
        serializer = SerializerProvider(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ProviderDetail(APIView):
    permission_classes = [IsSupervisor]
    throttle_classes = [UserRateThrottle]
    
    def get_object(self, pk):
        try:
            return Provider.objects.get(pk=pk, active=True)
        except Provider.DoesNotExist:
            raise NotFound("Proveedor no encontrado")

    def get(self, request, pk):
        # Verificar permisos específicos para GET
        if not request.user.is_authenticated or not hasattr(request.user, 'profile'):
            raise PermissionDenied("Usuario no autenticado o sin perfil")
        provider = self.get_object(pk)
        serializer = SerializerProvider(provider)
        return Response(serializer.data)

    def put(self, request, pk):
        """
        Actualiza un proveedor existente
        """
        provider = self.get_object(pk)
        
        # Pasar el usuario al contexto del serializador
        serializer = SerializerProvider(
            provider, 
            data=request.data,
            context={'user': request.user, 'request': request}
        )
        
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def patch(self, request, pk):
        """
        Actualización parcial de un proveedor
        """
        provider = self.get_object(pk)
        
        serializer = SerializerProvider(
            provider,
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
        Eliminación lógica (soft delete) de un proveedor
        """
        provider = self.get_object(pk)
        
        # Verificar si el proveedor tiene productos asociados antes de eliminar
        if hasattr(provider, 'products') and provider.products.filter(active=True).exists():
            return Response(
                {"error": "No se puede eliminar el proveedor porque tiene productos asociados"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Eliminación lógica
        provider.active = False
        provider.updated_by = request.user
        provider.save()
        
        return Response(
            {"message": "Proveedor eliminado correctamente"},
            status=status.HTTP_204_NO_CONTENT
        )


class ProviderInactiveList(APIView):
    permission_classes = [IsSupervisor]
    throttle_classes = [UserRateThrottle]
    
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['identification_type', 'rating']
    search_fields = ['name', 'identification_number', 'contact', 'email']
    ordering_fields = ['name', 'rating', 'creation_date']
    ordering = ['-creation_date']  # Ordenar por fecha de eliminación (más recientes primero)
    pagination_class = CustomPagination

    def filter_queryset(self, queryset):
        for backend in self.filter_backends:
            queryset = backend().filter_queryset(self.request, queryset, self)
        return queryset

    def get(self, request):
        """
        Lista de proveedores inactivos (eliminados lógicamente)
        Solo accesible para supervisores y administradores
        """
        # Solo proveedores con active=False (eliminados lógicamente)
        queryset = Provider.objects.filter(active=False)
        
        # Aplicar filtros, búsqueda y ordenamiento
        queryset = self.filter_queryset(queryset)
        
        # Paginar los resultados
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request)
        
        if page is not None:
            serializer = SerializerProvider(page, many=True)
            return paginator.get_paginated_response(serializer.data)
        
        # Si no hay paginación, devolver todos los resultados
        serializer = SerializerProvider(queryset, many=True)
        return Response(serializer.data)
    

class ProviderRestore(APIView):
    permission_classes = [IsSupervisor]
    throttle_classes = [UserRateThrottle]
    
    def post(self, request, pk):
        """
        Restaurar un proveedor previamente eliminado (soft delete)
        """
        try:
            provider = Provider.objects.get(pk=pk, active=False)
        except Provider.DoesNotExist:
            raise NotFound("Proveedor inactivo no encontrado")
        
        # Restaurar el proveedor
        provider.active = True
        provider.updated_by = request.user
        provider.save()
        
        return Response(
            {"message": "Proveedor restaurado correctamente"},
            status=status.HTTP_200_OK
        )
            
            
class ProviderRate(APIView):
    permission_classes = [IsSupervisor]
    throttle_classes = [UserRateThrottle]
    
    def get_object(self, pk):
        """
        Obtiene un proveedor activo por ID o lanza una excepción 404
        """
        try:
            return Provider.objects.get(pk=pk, active=True)
        except Provider.DoesNotExist:
            raise NotFound("Proveedor no encontrado")

    def post(self, request, pk):
        """
        Actualiza la calificación de un proveedor
        """
        provider = self.get_object(pk)
        
        # Validar que el rating esté presente
        new_rating = request.data.get('rating')
        if not new_rating:
            return Response(
                {'error': 'Se requiere una calificación'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Validar que el rating esté en el rango correcto
        if not (1 <= new_rating <= 5):
            return Response(
                {'error': 'La calificación debe ser un número entre 1 y 5'},
                status=status.HTTP_400_BAD_REQUEST
            )
            
        # Actualizar la calificación usando el método del modelo
        try:
            provider.update_rating(new_rating)
            provider.updated_by = request.user
            provider.save()
        except ValidationError as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Devolver el proveedor actualizado
        serializer = SerializerProvider(provider)
        return Response({
            'message': f'Calificación actualizada a {new_rating}',
            'provider': serializer.data
        })
