# apps/inventory/urls.py
from django.urls import path
from apps.inventory.views import InventoryItemDetail
from apps.inventory.views import InventoryItemExport
from apps.inventory.views import InventoryItemList
from apps.inventory.views import InventoryItemLowStock
from apps.inventory.views import InventoryItemOverstock
from apps.inventory.views import InventoryItemUpdateQuantity
from apps.inventory.views import InventoryMovementByLocation
from apps.inventory.views import InventoryMovementByProduct
from apps.inventory.views import InventoryMovementDetail
from apps.inventory.views import InventoryMovementList
from apps.inventory.views import InventoryProductLocationDetailView
from apps.inventory.views import InventoryProductLocationView
from apps.inventory.views import StockAlertDetail
from apps.inventory.views import StockAlertList
from apps.inventory.views import StockAlertResolve
from apps.inventory.views import StockAlertUnresolved

urlpatterns = [
    # Items de inventario ojo con las dos primeras validar si las podemos usar o las borramos
    path('items/', InventoryItemList.as_view(), name='inventory-item-list'),
    path('items/export/', InventoryItemExport.as_view(), name='inventory-item-export'),
    path('items/<int:pk>/', InventoryItemDetail.as_view(), name='inventory-item-detail'),
    path('items/<int:pk>/update-quantity/', InventoryItemUpdateQuantity.as_view(), name='inventory-item-update-quantity'),
    path('items/low-stock/', InventoryItemLowStock.as_view(), name='inventory-item-low-stock'),
    path('items/overstock/', InventoryItemOverstock.as_view(), name='inventory-item-overstock'),
    
    # Movimientos de inventario
    path('movements/', InventoryMovementList.as_view(), name='inventory-movement-list'),
    path('movements/<str:movement_code>/', InventoryMovementDetail.as_view(), name='inventory-movement-detail'),
    path('movements/by-product/<str:code_bar>/', InventoryMovementByProduct.as_view(), name='inventory-movement-by-product'),
    path('movements/by-location/<str:code>/', InventoryMovementByLocation.as_view(), name='inventory-movement-by-location'),
    
    # Alertas de stock
    path('alerts/', StockAlertList.as_view(), name='stock-alert-list'),
    path('alerts/<int:pk>/', StockAlertDetail.as_view(), name='stock-alert-detail'),
    path('alerts/<int:pk>/resolve/', StockAlertResolve.as_view(), name='stock-alert-resolve'),
    path('alerts/unresolved/', StockAlertUnresolved.as_view(), name='stock-alert-unresolved'),
    
    # ✅ URLs para consultar ubicaciones de productos
    path('inventory-product-locations/', InventoryProductLocationView.as_view(), name='product-locations-list'),
    path('inventory-product-locations/<str:product_barcode>/', InventoryProductLocationDetailView.as_view(), name='product-locations-by-product'),
    path('inventory-product-locations/<str:product_barcode>/<str:location_code>/', InventoryProductLocationDetailView.as_view(), name='product-location-detail'),
]
