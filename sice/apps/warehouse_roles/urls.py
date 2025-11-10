from django.urls import path
from apps.warehouse_roles.views import MyWarehouseSellerInfoView
from apps.warehouse_roles.views import WarehouseAssignmentListCreateView
from apps.warehouse_roles.views import WarehouseAssignmentRetrieveUpdateDestroyView
from apps.warehouse_roles.views import WarehouseRoleListView
from apps.warehouse_roles.views import WarehouseSellersListView

app_name = 'warehouse_roles'

urlpatterns = [
    path('roles/', WarehouseRoleListView.as_view(), name='warehouse-role-list'),
    path('assignments/', WarehouseAssignmentListCreateView.as_view(), name='warehouse-assignment-list'),
    path('assignments/<int:pk>/', WarehouseAssignmentRetrieveUpdateDestroyView.as_view(), name='warehouse-assignment-detail'),
    path(
        'warehouses/<int:warehouse_id>/sellers/',
        WarehouseSellersListView.as_view(),
        name='warehouse-sellers-list'
    ),
    
    # ✅ COMPLEMENTO: Información del vendedor actual
    path(
        'my-warehouse-seller-info/',
        MyWarehouseSellerInfoView.as_view(),
        name='my-warehouse-seller-info'
    ),
]