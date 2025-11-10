from django.urls import path
from apps.warehouse.views import LocationCapacityReportView
from apps.warehouse.views import LocationInventoryDetailView
from apps.warehouse.views import LocationInventoryListView
from apps.warehouse.views import LocationInventoryTransferView
from apps.warehouse.views import LocationListCreateView
from apps.warehouse.views import LocationRetrieveUpdateDestroyView
from apps.warehouse.views import LocationStockAlertsView
from apps.warehouse.views import LocationTypeReportView
from apps.warehouse.views import MyAssignedWarehousesView   
from apps.warehouse.views import UserWarehouseAssignmentListView   
  
urlpatterns = [
    # URLs para ubicaciones
    path('locations/', LocationListCreateView.as_view(), name='location-list'),
    path('locations/<int:pk>/', LocationRetrieveUpdateDestroyView.as_view(), name='location-detail'),
    path('locations/report/capacity/', LocationCapacityReportView.as_view(), name='location-capacity-report'),
    path('locations/report/type/', LocationTypeReportView.as_view(), name='location-type-report'),
    # URLs para inventario por ubicación
    path('locations/inventory/', LocationInventoryListView.as_view(), name='location-inventory-list'),
    path('locations/<int:pk>/inventory/', LocationInventoryDetailView.as_view(), name='location-inventory-detail'),
    path('locations/<int:pk>/inventory/alerts/', LocationStockAlertsView.as_view(), name='location-inventory-alerts'),
    path('locations/<int:pk>/inventory/transfer/', LocationInventoryTransferView.as_view(), name='location-inventory-transfer'),
    # Usuarios con asignaciones a warehouses
    path(
        'user-assignments/', 
        UserWarehouseAssignmentListView.as_view(), 
        name='user-warehouse-assignments-list'
    ),
    
    # Mis warehouses asignados (para obtener location_id)
    path(
        'my-assigned-warehouses/', 
        MyAssignedWarehousesView.as_view(), 
        name='my-assigned-warehouses'
    ),
]