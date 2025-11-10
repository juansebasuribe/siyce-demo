from django.urls import path
from apps.cart.views import CartAddItemView
from apps.cart.views import CartAdminDetailView
from apps.cart.views import CartBulkDeleteView
from apps.cart.views import CartClearView
from apps.cart.views import CartCloseAndCreateOrderView
from apps.cart.views import CartDetailView
from apps.cart.views import CartItemDetailView
from apps.cart.views import CartItemsListView
from apps.cart.views import CartItemUpdatePriceView
from apps.cart.views import CartListView
from apps.cart.views import CartSummaryView
from apps.cart.views import CartStatusCheckView
'''
class DebugCartAddItemView(CartAddItemView):
    def post(self, request):
        #print("🔴🔴🔴 ESTAMOS EN DebugCartAddItemView 🔴🔴🔴")
        return super().post(request)
'''
urlpatterns = [
    # Carrito principal
    path('', CartDetailView.as_view(), name='cart-detail'),
    path('summary/', CartSummaryView.as_view(), name='cart-summary'),#ok
    path('cart/close-and-create-order/', CartCloseAndCreateOrderView.as_view(), name='cart-close-create-order'),
    
    # Items del carrito
    path('items/', CartItemsListView.as_view(), name='cart-items-list'),#ok
    path('items/add/', CartAddItemView.as_view(), name='cart-add-item'),#ok
    path('items/<str:bar_code>/update-price/', CartItemUpdatePriceView.as_view(), name='cart-item-update-price'),
    path('items/clear/', CartClearView.as_view(), name='cart-clear'),#ok
    path('items/by-barcode/<str:bar_code>/', CartItemDetailView.as_view(), name='cart-item-detail-by-barcode'),#ok
    
    # Administrar carrito
    path('admin/carts/', CartListView.as_view(), name='cart-list-admin'),
    path('admin/carts/<uuid:cart_uuid>/', CartAdminDetailView.as_view(), name='cart-admin-detail'),
    path('admin/carts/bulk-delete/', CartBulkDeleteView.as_view(), name='cart-bulk-delete'),
    
    #
    path('status-check/', CartStatusCheckView.as_view(), name='cart-status-check'),
]