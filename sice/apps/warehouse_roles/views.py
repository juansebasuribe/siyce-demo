from rest_framework import generics
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import PermissionDenied
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import OrderingFilter
from rest_framework.filters import SearchFilter
from rest_framework.permissions import IsAuthenticated

from apps.user.permissions import IsSupervisorOrAdmin
from apps.utils.pagination import CustomPagination
from apps.warehouse_roles.models import WarehouseAssignment
from apps.warehouse_roles.models import WarehouseRole
from apps.warehouse_roles.serializers import WarehouseAssignmentSerializer
from apps.warehouse_roles.serializers import WarehouseRoleSerializer

class WarehouseRoleListView(generics.ListCreateAPIView):
    """
    Vista para listar roles de warehouse
    """
    permission_classes = [IsSupervisorOrAdmin]
    queryset = WarehouseRole.objects.all()
    serializer_class = WarehouseRoleSerializer
    pagination_class = CustomPagination
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ['name', 'role_type', 'description']
    ordering_fields = ['role_type', 'name']
    ordering = ['role_type']
    
    def create(self, request, *args, **kwargs):
        """
        Crear un nuevo rol de warehouse
        """
        # La verificación de permisos ya la hace IsSupervisorOrAdmin
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        headers = self.get_success_headers(serializer.data)
        return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)


class WarehouseAssignmentListCreateView(generics.ListCreateAPIView):
    """
    Vista para listar y crear asignaciones de warehouse
    """
    permission_classes = [IsSupervisorOrAdmin]
    serializer_class = WarehouseAssignmentSerializer
    pagination_class = CustomPagination
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['warehouse', 'role', 'is_active']
    search_fields = ['user__username', 'user__email', 'warehouse__name', 'role__name']
    ordering_fields = ['assigned_date', 'user__username', 'warehouse__name']
    ordering = ['-assigned_date']

    def get_queryset(self):
        return WarehouseAssignment.objects.filter(is_active=True)

    def perform_create(self, serializer):
        serializer.save(assigned_by=self.request.user)


class WarehouseAssignmentRetrieveUpdateDestroyView(generics.RetrieveUpdateDestroyAPIView):
    """
    Vista para recuperar, actualizar y eliminar (soft delete) asignaciones
    """
    permission_classes = [IsSupervisorOrAdmin]
    serializer_class = WarehouseAssignmentSerializer
    queryset = WarehouseAssignment.objects.filter(is_active=True)

    def perform_destroy(self, instance):
        # Soft delete en lugar de eliminación física
        instance.is_active = False
        instance.save(update_fields=['is_active'])
        

class WarehouseSellersListView(generics.ListAPIView):
    """
    Vista ESPECÍFICA para listar solo vendedores de un warehouse
    (Complementa las vistas existentes)
    """
    permission_classes = [IsSupervisorOrAdmin]
    serializer_class = WarehouseAssignmentSerializer
    pagination_class = CustomPagination
    
    def get_queryset(self):
        warehouse_id = self.kwargs.get('warehouse_id')
        return WarehouseAssignment.objects.filter(
            warehouse_id=warehouse_id,
            role__role_type='warehouse_seller',  # ✅ Solo vendedores
            is_active=True
        ).select_related('user', 'warehouse', 'role')

class MyWarehouseSellerInfoView(generics.ListAPIView):
    """
    Vista para que un vendedor vea SU PROPIA información de warehouse
    """
    permission_classes = [IsAuthenticated]
    serializer_class = WarehouseAssignmentSerializer
    
    def get_queryset(self):
        return WarehouseAssignment.objects.filter(
            user=self.request.user,
            role__role_type='warehouse_seller',  # ✅ Solo rol de vendedor
            is_active=True
        ).select_related('warehouse', 'role')