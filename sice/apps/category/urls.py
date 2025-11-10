from django.urls import path
from apps.category.views import CategoryDetail
from apps.category.views import CategoryInactiveList
from apps.category.views import CategoryList
from apps.category.views import CategoryRestore
from apps.category.views import CategorySubcategories
from apps.category.views import CategoryTree

urlpatterns = [
    path('categories/', CategoryList.as_view(), name='category-list'),
    path('categories/<int:pk>/', CategoryDetail.as_view(), name='category-detail'),
    path('categories/<int:pk>/restore/', CategoryRestore.as_view(), name='category-restore'),
    path('categories/inactive/', CategoryInactiveList.as_view(), name='category-inactive'),
    path('categories/tree/', CategoryTree.as_view(), name='category-tree'),
    path('categories/<int:pk>/subcategories/', CategorySubcategories.as_view(), name='category-subcategories'),
]