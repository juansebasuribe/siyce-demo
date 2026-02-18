from django.urls import path
from apps.order.views import (
    AccountsReceivableView,
    OrderCancelView,
    OrderDetailView,
    OrderDownloadPDFView,
    OrderListCreateView,
    OrderMarkPaidView,
    OrderPDFView,
    OrderSummaryView,
)
from apps.order.views_excel import AccountsReceivableExportView

app_name = 'order'

urlpatterns = [
    path('orders/', OrderListCreateView.as_view(), name='order-list-create'),
    path('orders/summary/', OrderSummaryView.as_view(), name='order-summary'),
    path('orders/<uuid:order_uuid>/', OrderDetailView.as_view(), name='order-detail'),
    path('orders/<uuid:order_uuid>/cancel/', OrderCancelView.as_view(), name='order-cancel'),
    #url para generar y descargar los pdf
    path('orders/pdf/<str:order_identifier>/', OrderPDFView.as_view(), name='order-pdf'),
    path('orders/pdf/<str:order_identifier>/download/', OrderDownloadPDFView.as_view(), name='order-pdf-download'),
    
    path('orders/accounts-receivable/', AccountsReceivableView.as_view(), name='accounts-receivable'),
    path('orders/accounts-receivable/export/', AccountsReceivableExportView.as_view(), name='accounts-receivable-export'),
    path('orders/<str:order_identifier>/mark-paid/', OrderMarkPaidView.as_view(), name='order-mark-paid'),
]