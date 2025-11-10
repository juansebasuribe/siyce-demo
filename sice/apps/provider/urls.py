from django.urls import path
from apps.provider.views import ProviderInactiveList
from apps.provider.views import ProviderDetail
from apps.provider.views import ProviderList
from apps.provider.views import ProviderRate
from apps.provider.views import ProviderRestore

urlpatterns = [
    path('providers/', ProviderList.as_view(), name='provider-list'),
    path('providers/<int:pk>/', ProviderDetail.as_view(), name='provider-detail'),
    path('providers/inactive/', ProviderInactiveList.as_view(), name='provider-inactive-list'),
    path('providers/<int:pk>/restore/', ProviderRestore.as_view(), name='provider-restore'),
    path('providers/<int:pk>/rate/', ProviderRate.as_view()),
]