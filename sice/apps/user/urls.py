from django.urls import path
from apps.user.views import ChangeRoleAPIView
from apps.user.views import MyProfileAPIView
from apps.user.views import UserDetailAPIView
from apps.user.views import UserListAPIView
from apps.user.views import UserProfileDetailAPIView
from apps.user.views import UserProfileListAPIView

urlpatterns = [
    # URLs para gestión de usuarios
    path('users/', UserListAPIView.as_view(), name='user-list'),
    path('users/<int:pk>/', UserDetailAPIView.as_view(), name='user-detail'),
    
    # URLs para gestión de perfiles
    path('profiles/', UserProfileListAPIView.as_view(), name='profile-list'),
    path('profiles/<int:pk>/', UserProfileDetailAPIView.as_view(), name='profile-detail'),
    
    # URLs para acciones específicas
    path('my-profile/<int:pk>/', MyProfileAPIView.as_view(), name='my-profile'),
    path('profiles/<int:pk>/change-role/', ChangeRoleAPIView.as_view(), name='change-role'),
]