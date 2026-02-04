# apps/product/urls.py
from django.urls import path
from django.urls import re_path
from apps.product.views import ProductActivate
from apps.product.views import ProductDetailSimpleByCode
from apps.product.views import ProductImageDetailView
from apps.product.views import ProductImagesView
from apps.product.views import ProductInactiveList
from apps.product.views import ProductListSimple
from apps.product.views import ProductListAssigned
from apps.product.views import ProductProviderRelationshipView
from apps.product.views import ProviderProductsView
from apps.product.views import SetPrimaryProvider

urlpatterns = [
    # Rutas para productos
    path('products/simple/', ProductListSimple.as_view(), name='product-list'),
    path('products/assigned/', ProductListAssigned.as_view(), name='product-assigned-list'),
    
    path('products/inactive/', ProductInactiveList.as_view(), name='product-inactive-list'),
    path('products/code/simple/<str:bar_code>/', ProductDetailSimpleByCode.as_view(), name='product-detail-by-code'),
    path('products/<str:bar_code>/activate/', ProductActivate.as_view(), name='product-activate'),
    
    path('products/<str:bar_code>/providers/', ProductProviderRelationshipView.as_view(), name='product-providers'),
    path('products/<str:bar_code>/providers/<int:provider_id>/', ProductProviderRelationshipView.as_view(), name='product-provider-detail'),
    path('products/<str:bar_code>/providers/<int:provider_id>/set-primary/', SetPrimaryProvider.as_view(), name='product-provider-set-primary'),

    path('products/<str:bar_code>/images/', ProductImagesView.as_view(), name='product-images'),
    path('products/<str:bar_code>/images/<int:image_id>/', ProductImageDetailView.as_view(), name='product-image-detail'),
    
    path('providers/<int:provider_id>/products/', ProviderProductsView.as_view(), name='provider-products'),
]
