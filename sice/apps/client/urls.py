from django.urls import path, include
from apps.client import views

app_name = 'client'

urlpatterns = [
    # Clientes
    path('client/', views.ClientListCreateView.as_view(), name='client-list'),
    path('client/<str:identifier>/', views.ClientDetailView.as_view(), name='client-detail'),
    path('client/<str:identifier>/activate/', views.ClientActivateView.as_view(), name='client-activate'),
    path('client/<str:identifier>/credit-info/', views.ClientCreditInfoView.as_view(), name='client-credit'),

    # Direcciones anidadas
    path('client/<str:client_identifier>/addresses/', views.ClientAddressListView.as_view(), name='address-list'),
    path('client/<str:client_identifier>/addresses/<int:pk>/', views.ClientAddressDetailView.as_view(), name='address-detail'),
]