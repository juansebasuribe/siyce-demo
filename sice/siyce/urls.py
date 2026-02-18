from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.urls import path
from django.urls import include
from django.urls import re_path
from apps.user.views import JWTLogoutView

urlpatterns = [
    path('', include('apps.user.urls')),
    path('auth/', include('djoser.urls')),
    path('auth/', include('djoser.urls.jwt')),
    path('auth/', include('djoser.social.urls')),
    path('auth/jwt/logout/', JWTLogoutView.as_view(), name='jwt-logout'),
    path('api/user/v1/', include('apps.user.urls')),
    path('api/category/v1/', include('apps.category.urls')),
    path('api/provider/v1/', include('apps.provider.urls')),
    path('api/product/v1/', include('apps.product.urls')),
    path('api/warehouse/v1/', include('apps.warehouse.urls')),
    path('api/warehouse-roles/v1/', include('apps.warehouse_roles.urls')),
    path('api/inventory/v1/', include('apps.inventory.urls')),
    path('api/cart/v1/', include('apps.cart.urls')),
    path('api/order/v1/', include('apps.order.urls')),
    path("api/client/v1/", include('apps.client.urls')),
    # path("admin/", admin.site.urls),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
