from django.urls import path
from apps.order.views import (
    OrderListCreateView,
    OrderCancelView,
    OrderDetailView,
    OrderDownloadPDFView,
    OrderPDFView,
    OrderSummaryView
)
app_name = 'order'

urlpatterns = [
    path('orders/', OrderListCreateView.as_view(), name='order-list-create'),
    path('orders/summary/', OrderSummaryView.as_view(), name='order-summary'),
    path('orders/<uuid:order_uuid>/', OrderDetailView.as_view(), name='order-detail'),
    path('orders/<uuid:order_uuid>/cancel/', OrderCancelView.as_view(), name='order-cancel'),
    #url para generar y descargar los pdf
    path('orders/pdf/<str:order_identifier>/', OrderPDFView.as_view(), name='order-pdf'),
    path('orders/pdf/<str:order_identifier>/download/', OrderDownloadPDFView.as_view(), name='order-pdf-download'),
]