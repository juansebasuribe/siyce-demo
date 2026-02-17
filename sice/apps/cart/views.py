import  uuid
from django.db.models import Sum
from django.conf import settings
from decimal import Decimal, InvalidOperation
from django.core.exceptions import ValidationError
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, NotFound, ValidationError as DRFValidationError
from rest_framework.permissions import IsAuthenticatedOrReadOnly

from apps.product.models import Product
from apps.cart.models import Cart
from apps.cart.models import CartItem
from apps.cart.serializers import (
    CartSerializer, CartDetailSerializer, 
    CartItemSerializer, CartItemCreateSerializer,
    CartListAdminSerializer, CartCloseCreateOrderSerializer
)
from apps.cart.utils import (
    user_can_modify_cart, 
    user_can_modify_prices, 
    get_user_main_role, 
    get_user_warehouse_roles,
    get_user_roles_info
)

from decimal import Decimal, InvalidOperation
from apps.cart.services import CartService
from apps.product.service import PriceService
from apps.user.permissions import IsSupervisorOrAdmin, IsSeller
from apps.user.utils import get_user_role
from apps.user.utils import user_can_modify_cart
from apps.user.permissions import CartPermissions
from apps.utils.pagination import CustomPagination


class CartDetailView(APIView):
    """
    Vista para obtener y gestionar el carrito actual del usuario/sesión.
    """
    permission_classes = [CartPermissions]
    
    def get(self, request):
        """
        Obtiene el carrito actual del usuario/sesión.
        """
        try:
            #print(f"GET Cart - User: {request.user}, Authenticated: {request.user.is_authenticated}")
            cart = CartService.get_current_cart(request)
            serializer = CartDetailSerializer(cart)
            return Response(serializer.data)
        except Exception as e:
            #print(f"GET Cart Error: {str(e)}")
            return Response(
                {"error": str(e)}, 
                status=status.HTTP_400_BAD_REQUEST
            )
    
    def put(self, request):
        """
        Actualiza el carrito (notas, etc.).
        """
        try:
            
            cart = CartService.get_current_cart(request)
            cart = CartService.get_current_cart(request)
            serializer = CartSerializer(
                cart, 
                data=request.data, 
                partial=True
            )
            
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data)
            
            return Response(
                serializer.errors, 
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            return Response(
                {"error": str(e)}, 
                status=status.HTTP_400_BAD_REQUEST
            )
    
    def delete(self, request):
        """
        Vacía el carrito (elimina todos los items).
        """
        try:
            cart = CartService.get_current_cart(request)
            cart.clear()
            return Response(
                {"message": "Carrito vaciado correctamente"},
                status=status.HTTP_204_NO_CONTENT
            )
        except Exception as e:
            return Response(
                {"error": str(e)}, 
                status=status.HTTP_400_BAD_REQUEST
            )

class CartItemsListView(APIView):
    """
    Vista para listar y agregar items al carrito CON validación de stock.
    """
    permission_classes = [CartPermissions]
    pagination_class = CustomPagination
    
    def get(self, request):
        """
        Obtiene todos los items del carrito actual.
        """
        try:
            cart = CartService.get_current_cart(request)
            items = cart.items.select_related('product').all()
            
            paginator = self.pagination_class()
            page = paginator.paginate_queryset(items, request)
            
            if page is not None:
                serializer = CartItemSerializer(page, many=True)
                return paginator.get_paginated_response(serializer.data)
            
            serializer = CartItemSerializer(items, many=True)
            return Response(serializer.data)
            
        except Exception as e:
            return Response(
                {"error": "Error al obtener items del carrito"}, 
                status=status.HTTP_400_BAD_REQUEST
            )
    
    def _get_available_stock(self, product):
        """
        Obtiene el stock disponible para un producto.
        """
        try:
            # Usar la propiedad total_stock del modelo Product si existe
            if hasattr(product, 'total_stock'):
                stock = product.total_stock
                #print(f"Stock desde total_stock: {stock}")
                return stock if stock is not None else 0
            
            # Fallback: calcular desde InventoryItem
            from apps.inventory.models import InventoryItem
            total_stock = InventoryItem.objects.filter(
                product=product,
                active=True
            ).aggregate(total=Sum('quantity'))['total']
            
            stock = total_stock if total_stock is not None else 0
            #print(f"Stock calculado desde InventoryItem: {stock}")
            return stock
            
        except Exception as e:
            #print(f"Error al obtener stock: {e}")
            return 0

class CartItemDetailView(APIView):
    """
    Vista para gestionar un item específico del carrito por código de barras.
    """
    permission_classes = [CartPermissions]
    
    def get_object(self, bar_code, request):
        """
        Obtiene el CartItem por código de barras o devuelve 404.
        """
        try:
            cart = CartService.get_current_cart(request)
            
            # Buscar el producto por código de barras primero
            from apps.product.models import Product
            try:
                product = Product.objects.get(bar_code=bar_code)
            except Product.DoesNotExist:
                raise NotFound("Producto con este código de barras no encontrado")
            
            # Buscar el CartItem para este producto en el carrito actual
            item = CartItem.objects.select_related('product').get(
                product=product, 
                cart=cart,
                active=True
            )
            return item
        except CartItem.DoesNotExist:
            raise NotFound("Item no encontrado en el carrito")
    
    def get(self, request, bar_code):
        """
        Obtiene un item específico del carrito por código de barras.
        """
        try:
            #print(f"=== GET CartItemDetailView ===")
            #print(f"Bar code: {bar_code}")
            
            cart_item = self.get_object(bar_code, request)
            serializer = CartItemSerializer(cart_item)
            
            return Response(serializer.data)
            
        except NotFound as e:
            return Response(
                {"error": str(e)}, 
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            #print(f"Error inesperado en GET: {str(e)}")
            return Response(
                {"error": "Error interno del servidor"}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    def post(self, request, bar_code):
        """
        Elimina un item del carrito por código de barras (alternativa POST).
        """
        return self.delete(request, bar_code)
    
    def put(self, request, bar_code):

        """

        Actualiza un item del carrito (cantidad y descuento adicional) por código de barras CON validación de stock.

        """

        try:

            #print(f"=== PUT CartItemDetailView ===")
            #print(f"Bar code: {bar_code}, Request data: {request.data}")



            cart_item = self.get_object(bar_code, request)



            discount_raw = request.data.get('additional_discount_percent')

            discount_value = None

            if discount_raw is not None:
                user_role = get_user_main_role(request.user)
                if user_role not in ('seller', 'seller_executive'):
                    return Response(
                        {"error": "Solo los vendedores pueden aplicar descuentos adicionales"},
                        status=status.HTTP_403_FORBIDDEN
                    )
                try:
                    raw_value = str(discount_raw).strip()
                    discount_value = Decimal(raw_value or '0')
                except (InvalidOperation, TypeError):
                    return Response(
                        {"error": "El descuento adicional debe ser un número válido"},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                if discount_value < 0 or discount_value > Decimal('20'):
                    return Response(
                        {"error": "El descuento adicional debe estar entre 0% y 20%"},
                        status=status.HTTP_400_BAD_REQUEST
                    )



            new_quantity = request.data.get('quantity')
            if new_quantity is None:
                return Response(
                    {"error": "La cantidad es requerida"},
                    status=status.HTTP_400_BAD_REQUEST
                )



            try:
                new_quantity = int(new_quantity)
            except (ValueError, TypeError):
                return Response(
                    {"error": "La cantidad debe ser un número entero"},
                    status=status.HTTP_400_BAD_REQUEST
                )



            if new_quantity < 0:
                return Response(
                    {"error": "La cantidad debe ser mayor o igual a 0"},
                    status=status.HTTP_400_BAD_REQUEST

                )

            original_quantity = cart_item.quantity



            if new_quantity > cart_item.quantity:
                additional_quantity = new_quantity - cart_item.quantity
                available_stock = self._get_available_stock(cart_item.product)

                #print(f"Validando stock: Actual {cart_item.quantity}, Nueva {new_quantity}, Adicional {additional_quantity}, Disponible {available_stock}")

                if available_stock <= 0:
                    return Response(
                        {
                            "error": f"No hay stock disponible para el producto '{cart_item.product.name}'",
                            "product": cart_item.product.name,
                            "bar_code": cart_item.product.bar_code,
                            "available_stock": 0,
                            "requested_additional": additional_quantity
                        },
                        status=status.HTTP_400_BAD_REQUEST
                    )



                if additional_quantity > available_stock:
                    return Response(
                        {

                            "error": f"Stock insuficiente para actualizar el producto '{cart_item.product.name}'",
                            "product": cart_item.product.name,
                            "bar_code": cart_item.product.bar_code,
                            "available_stock": available_stock,
                            "current_quantity": cart_item.quantity,
                            "requested_quantity": new_quantity,
                            "missing_quantity": additional_quantity - available_stock
                        },
                        status=status.HTTP_400_BAD_REQUEST
                    )



            quantity_changed = new_quantity != original_quantity
            if quantity_changed:
                cart_item.quantity = new_quantity



            if discount_value is not None:
                cart_item.set_additional_discount(discount_value)
                cart_item.user_modification = request.user



            if quantity_changed or discount_value is not None:
                cart_item.save()

            serializer = CartItemSerializer(cart_item)
            #print(f"Item actualizado: {cart_item.product.name}, Nueva cantidad: {cart_item.quantity}")
            return Response(serializer.data)

        except NotFound as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_404_NOT_FOUND
            )

        except Exception as e:
            #print(f"Error inesperado en PUT: {str(e)}")
            return Response(
                {"error": "Error interno del servidor"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )



    def delete(self, request, bar_code):
        """
        Elimina un item del carrito por código de barras.
        """
        try:
            #print(f"=== DELETE CartItemDetailView ===")
            #print(f"Bar code: {bar_code}")
            
            cart_item = self.get_object(bar_code, request)
            product_name = cart_item.product.name
            cart_id = cart_item.cart.id
            quantity = cart_item.quantity
            
            #print(f"Eliminando: {product_name} (cantidad: {quantity}) del carrito {cart_id}")
            
            # Eliminar el item (NO devuelve stock al inventario)
            cart_item.hard_delete()
            
            # Actualizar totales del carrito
            cart_item.cart.update_totals()
            
            #print(f"Item eliminado exitosamente. Inventario NO afectado.")
            return Response(
                {
                    "success": True,
                    "message": f"Producto '{product_name}' eliminado del carrito",
                    "cart_total": cart_item.cart.total_items,
                    "cart_total_price": str(cart_item.cart.total_price)
                },
                status=status.HTTP_200_OK
            )
            
        except NotFound as e:
            #print(f"Error: {str(e)}")
            return Response(
                {"error": str(e)}, 
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            #print(f"Error inesperado en DELETE: {str(e)}")
            import traceback
            #print(f"Traceback: {traceback.format_exc()}")
            return Response(
                {"error": "Error interno del servidor"}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    def _get_available_stock(self, product):
        """
        Obtiene el stock disponible para un producto.
        """
        try:
            # Usar la propiedad total_stock del modelo Product si existe
            if hasattr(product, 'total_stock'):
                return product.total_stock if product.total_stock is not None else 0
            
            # Fallback: calcular desde InventoryItem
            from apps.inventory.models import InventoryItem
            total_stock = InventoryItem.objects.filter(
                product=product,
                active=True
            ).aggregate(total=Sum('quantity'))['total']
            
            return total_stock if total_stock is not None else 0
            
        except Exception as e:
            #print(f"Error al obtener stock: {e}")
            return 0

class CartAddItemView(APIView):
    """
    Vista específica para agregar items al carrito por código de barras.
    SOLO seller_executive puede modificar precios.
    Vendedor T&T tiene 20% de descuento automático.
    """
    permission_classes = [CartPermissions]
    
    def post(self, request):
        """
        Agrega un producto al carrito usando código de barras.
        """
        # ✅ DEFINIR product AL INICIO para evitar UnboundLocalError
        product = None
        
        try:
            from .utils import user_can_modify_cart, user_can_modify_prices, get_user_main_role, calculate_price_by_role
            
            user_role = get_user_main_role(request.user)
            #print(f"🔍 Usuario: {request.user.username}, Rol: {user_role}")
            
            if not user_can_modify_cart(request.user):
                return Response(
                    {
                        "error": "No tiene permisos para agregar items al carrito",
                        "your_role": user_role,
                        "required_roles": "editor, supervisor, manager, seller, seller_tt, seller_executive"
                    },
                    status=status.HTTP_403_FORBIDDEN
                )
            
            cart = CartService.get_current_cart(request)
            bar_code = request.data.get('bar_code')
            quantity = int(request.data.get('quantity', 1))
            replace = request.data.get('replace_quantity', False)
            custom_price = request.data.get('custom_price')
            price_type = request.data.get('price_type')
            
            if not bar_code:
                return Response(
                    {"error": "El código de barras (bar_code) es requerido"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )

            if price_type is not None and price_type not in ('retail', 'wholesale'):
                return Response(
                    {"error": "price_type debe ser 'retail' o 'wholesale'"},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Verificar permisos para modificar precios
            if custom_price is not None and not user_can_modify_prices(request.user):
                return Response(
                    {
                        "error": "No tiene permisos para modificar precios. Solo el vendedor ejecutivo puede modificar precios.",
                        "your_role": user_role,
                        "required_role": "seller_executive"
                    },
                    status=status.HTTP_403_FORBIDDEN
                )
            
            # ✅ OBTENER PRODUCTO - con manejo de errores robusto
            try:
                product = Product.objects.get(bar_code=bar_code, active=True)
                #print(f"📦 Producto encontrado: {product.name}, Precio retail: {product.retail_price}")
            except Product.DoesNotExist:
                return Response(
                    {"error": "Producto con código de barras no encontrado o inactivo"}, 
                    status=status.HTTP_404_NOT_FOUND
                )
            except Exception as e:
                #print(f"❌ Error al obtener producto: {str(e)}")
                return Response(
                    {"error": "Error al buscar el producto"},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )
            
            # ✅ VERIFICAR que product está definida antes de continuar
            if product is None:
                return Response(
                    {"error": "Producto no disponible"},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Verificar que el producto tenga retail_price
            if not hasattr(product, 'retail_price') or product.retail_price is None:
                return Response(
                    {"error": "El producto no tiene un precio de venta asignado"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # ✅ DETERMINAR PRECIO SEGÚN ROL
            final_unit_price = self._determine_final_price(
                product,
                request.user,
                custom_price=custom_price,
                price_type=price_type
            )
            
            # ✅ AHORA product está garantizada que está definida
            #print(f"✅ Precio calculado para {product.name}: {final_unit_price}")
            #print(f"🔍 Carrito: {cart.id}, Usuario: {request.user.username}")
            
            # VALIDACIÓN DE STOCK - Verificar disponibilidad
            available_stock = self._get_available_stock(product)
            #print(f"📊 Stock disponible para {product.name}: {available_stock}, Cantidad solicitada: {quantity}")
            
            if available_stock <= 0:
                return Response(
                    {
                        "error": f"No hay stock disponible para el producto '{product.name}'",
                        "product": product.name,
                        "bar_code": product.bar_code,
                        "available_stock": 0,
                        "requested_quantity": quantity
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Para productos existentes en el carrito, calcular la cantidad total
            existing_quantity = 0
            try:
                existing_item = cart.items.get(product=product)
                existing_quantity = existing_item.quantity
            except CartItem.DoesNotExist:
                existing_item = None
            if replace:
                total_quantity = quantity
            else:
                total_quantity = existing_quantity + quantity
            
            if total_quantity > available_stock:
                return Response(
                    {
                        "error": f"Stock insuficiente para el producto '{product.name}'",
                        "product": product.name,
                        "bar_code": product.bar_code,
                        "available_stock": available_stock,
                        "existing_in_cart": existing_quantity,
                        "requested_quantity": quantity,
                        "total_required": total_quantity,
                        "missing_quantity": total_quantity - available_stock
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            #print(f"✅ Stock validado correctamente. Precio final: {final_unit_price}")
            
            # ✅ AGREGAR ITEM AL CARRITO con debug extendido
            #print("🔄 Llamando a cart.add_item()...")
            cart_item = cart.add_item(
                product, 
                quantity, 
                replace_quantity=replace,
                unit_price=final_unit_price,
                user=request.user
            )
            
            # ✅ VERIFICAR que cart_item no sea None
            if cart_item is None:
                #print("❌ ERROR: cart.add_item() retornó None")
                return Response(
                    {"error": "Error al agregar el producto al carrito"},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )
            
            #print(f"✅ CartItem creado: ID {cart_item.id}")
            
            # ✅ VERIFICAR que el CartItem se guardó en la base de datos
            try:
                cart_item_refreshed = CartItem.objects.get(id=cart_item.id)
                #print(f"✅ CartItem confirmado en BD: ID {cart_item_refreshed.id}")
            except CartItem.DoesNotExist:
                #print("❌ ERROR: CartItem no se guardó en la base de datos")
                return Response(
                    {"error": "Error al guardar el item en el carrito"},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )
            
            # ✅ SERIALIZAR Y RESPONDER
            serializer = CartItemSerializer(cart_item)
            
            # Respuesta con información del precio aplicado
            response_data = serializer.data
            applied_price_type = price_type or (
                'wholesale' if user_role == 'seller_tt' else 'retail'
            )
            wholesale_price = getattr(product, 'wholesale_price', None)
            retail_price = product.retail_price
            discount_percentage = 0
            if (
                applied_price_type == 'wholesale'
                and retail_price
                and wholesale_price
                and Decimal(str(wholesale_price)) < Decimal(str(retail_price))
            ):
                discount_percentage = int(
                    ((Decimal(str(retail_price)) - Decimal(str(wholesale_price))) / Decimal(str(retail_price))) * 100
                )
            response_data['price_info'] = {
                'retail_price': str(retail_price),
                'wholesale_price': str(wholesale_price) if wholesale_price is not None else None,
                'final_price': str(final_unit_price),
                'price_type': applied_price_type,
                'discount_applied': discount_percentage > 0,
                'discount_percentage': f'{discount_percentage}%',
                'price_modified_by_user': custom_price is not None and user_can_modify_prices(request.user)
            }
            
            #print(f"✅ Respuesta exitosa - Producto agregado al carrito")
            return Response(
                response_data, 
                status=status.HTTP_201_CREATED
            )
            
        except (DRFValidationError, ValidationError) as e:
            #print(f"❌ Error de validación: {str(e)}")
            return Response(
                {"error": str(e)}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            import traceback
            print(f"❌ Error inesperado en CartAddItemView: {str(e)}")
            print(f"📝 Traceback: {traceback.format_exc()}")
            if settings.DEBUG:
                return Response(
                    {"error": "Error interno del servidor", "detail": str(e)},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )
            return Response(
                {"error": "Error interno del servidor"}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    def _determine_final_price(self, product, user, custom_price=None, price_type=None):
        """
        Determina el precio final según el rol del usuario y si hay precio personalizado.
        """
        from .utils import user_can_modify_prices, calculate_price_by_role, get_user_main_role
        from decimal import Decimal
        
        # ✅ Si es vendedor ejecutivo y proporciona precio personalizado, validarlo
        if custom_price is not None and user_can_modify_prices(user):
            try:
                custom_price = Decimal(str(custom_price))
                base_price = product.retail_price
                if price_type == 'wholesale' and getattr(product, 'wholesale_price', None) is not None:
                    base_price = product.wholesale_price
                
                # Validar rangos de precio - 10% descuento, 40% aumento
                max_discount = Decimal('0.10')  # 10% descuento máximo
                max_increase = Decimal('1.40')  # 40% aumento máximo
                
                min_allowed = base_price * (1 - max_discount)
                max_allowed = base_price * max_increase
                
                if custom_price < min_allowed:
                    raise ValidationError(
                        f"El precio no puede ser menor a {min_allowed:.2f} "
                        f"(máximo {max_discount*100}% de descuento)"
                    )
                
                if custom_price > max_allowed:
                    raise ValidationError(
                        f"El precio no puede ser mayor a {max_allowed:.2f} "
                        f"(máximo {max_increase*100}% de aumento)"
                    )
                
                #print(f"✅ Precio personalizado por seller_executive: {base_price} -> {custom_price}")
                return custom_price
                
            except (ValueError, ValidationError) as e:
                #print(f"❌ Error en precio personalizado: {str(e)}")
                raise  # Re-lanzar la excepción
        
        # Si el usuario puede elegir tipo de precio, respetarlo
        if price_type in ('retail', 'wholesale'):
            if price_type == 'wholesale' and getattr(product, 'wholesale_price', None) is not None:
                return Decimal(str(product.wholesale_price))
            return Decimal(str(product.retail_price))

        # ✅ Para todos los usuarios, calcular precio según rol
        role_price = calculate_price_by_role(product, user)
        #print(f"✅ Precio calculado por rol: {product.retail_price} -> {role_price}")
        return role_price
    
    def _get_available_stock(self, product):
        """
        Obtiene el stock disponible para un producto.
        """
        try:
            if hasattr(product, 'total_stock'):
                stock = product.total_stock
                return stock if stock is not None else 0
            
            from apps.inventory.models import InventoryItem
            from django.db.models import Sum
            
            total_stock = InventoryItem.objects.filter(
                product=product,
                active=True
            ).aggregate(total=Sum('quantity'))['total']
            
            return total_stock if total_stock is not None else 0
            
        except Exception as e:
            #print(f"❌ Error al obtener stock: {e}")
            return 0

class CartClearView(APIView):
    """
    Vista para vaciar completamente el carrito.
    """
    permission_classes = [CartPermissions]
    
    def post(self, request):
        """
        Vacía todo el carrito.
        """
        try:
            cart = CartService.get_current_cart(request)
            cart.items.all().delete()
            cart.update_totals()
            
            return Response(
                {"message": "Carrito vaciado correctamente"},
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {"error": str(e)}, 
                status=status.HTTP_400_BAD_REQUEST
            )

class CartSummaryView(APIView):
    """
    Vista para obtener un resumen del carrito (más ligero).
    """
    permission_classes = [CartPermissions]
    
    def get(self, request):
        """
        Obtiene resumen del carrito (solo información básica).
        """
        try:
            cart = CartService.get_current_cart(request)
            
            summary = {
                'id': cart.id,
                'cart_uuid': str(cart.cart_uuid),
                'total_items': cart.total_items,
                'total_price': str(cart.total_price),
                'items_count': cart.get_items_count(),
                'is_expired': cart.is_expired(),
                'is_active': cart.is_active
            }
            
            return Response(summary)
        except Exception as e:
            return Response(
                {"error": str(e)}, 
                status=status.HTTP_400_BAD_REQUEST
            )
            
class CartListView(APIView):
    """
    Vista para listar todos los carritos activos con información de sus dueños.
    Solo accesible para supervisores y administradores.
    """
    permission_classes = [IsSupervisorOrAdmin]  # O el permiso que prefieras
    pagination_class = CustomPagination
    
    def get(self, request):
        """
        Lista todos los carritos activos con información de sus usuarios.
        """
        try:
            # Obtener todos los carritos activos con información del usuario
            carts = Cart.objects.filter(
                active=True,
                is_active=True
            ).select_related('user').prefetch_related('items').order_by('-creation_date')
            
            # Filtrar por usuario si se proporciona el parámetro
            user_id = request.query_params.get('user_id')
            if user_id:
                try:
                    carts = carts.filter(user_id=user_id)
                except ValueError:
                    return Response(
                        {"error": "user_id debe ser un número válido"},
                        status=status.HTTP_400_BAD_REQUEST
                    )
            
            # Filtrar por username si se proporciona
            username = request.query_params.get('username')
            if username:
                carts = carts.filter(user__username__icontains=username)
            
            # Paginación
            paginator = self.pagination_class()
            page = paginator.paginate_queryset(carts, request)
            
            if page is not None:
                serializer = CartListAdminSerializer(page, many=True)
                return paginator.get_paginated_response(serializer.data)
            
            serializer = CartListAdminSerializer(carts, many=True)
            return Response(serializer.data)
            
        except Exception as e:
            return Response(
                {"error": "Error al obtener la lista de carritos"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

class CartCloseAndCreateOrderView(APIView):
    """
    View para cerrar el carrito actual y crear una nueva orden
    VERSIÓN MEJORADA CON MEJOR MANEJO DE ERRORES
    """
    permission_classes = [CartPermissions]
    
    def post(self, request):
        """
        Cierra el carrito activo del usuario y crea una orden
        """
        #print("🎯🎯🎯 DEBUG INICIO - CartCloseAndCreateOrderView 🎯🎯🎯")
        #print(f"🎯 INICIANDO CartCloseAndCreateOrderView para usuario: {request.user.username}")
        #print(f"🎯 Datos recibidos: {request.data}")
        
        serializer = CartCloseCreateOrderSerializer(data=request.data)
        if serializer.is_valid():
            shipping_address = serializer.validated_data['shipping_address']
            location_id = serializer.validated_data['location_id']
            client = serializer.validated_data['client_identifier']
            payment_type = serializer.validated_data.get('payment_type', 'cash')
            notes = serializer.validated_data.get('notes', '')
            
            #print(f"🎯 Dirección de envío válida: {shipping_address}")
            #print(f"🎯 Location ID válido: {location_id}")
            
            try:
                cart_service = CartService()
                
                # Obtener carrito activo del usuario
                #print(f"🎯 Obteniendo carrito activo para usuario: {request.user.username}")
                active_cart = CartService.get_current_cart(request)
                #print(f"📦 Carrito activo obtenido: {active_cart.cart_uuid}")
                #print(f"📦 Items en carrito: {active_cart.items.count()}")
                #print(f"📦 Total precio: {active_cart.total_price}")
                
                # ✅ VERIFICACIÓN EXTRA: Check si el carrito ya tiene orden
                if hasattr(active_cart, 'order') and active_cart.order is not None:
                    return Response(
                        {
                            'detail': 'Este carrito ya tiene una orden asociada. Por favor, use un carrito nuevo.',
                            'existing_order_uuid': str(active_cart.order.order_uuid)
                        },
                        status=status.HTTP_400_BAD_REQUEST
                    )
                
                # Verificar que el carrito tenga items
                if active_cart.items.count() == 0:
                    return Response(
                        {'detail': 'El carrito está vacío. Agregue productos antes de cerrar.'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                
                # Cerrar carrito y crear orden
                #print("🎯 Llamando a close_cart_and_create_order...")
                result = cart_service.close_cart_and_create_order(
                    cart=active_cart,
                    shipping_address=shipping_address,
                    user=request.user,
                    location_id=location_id,
                    client=client,
                    payment_type=payment_type,
                    notes=notes
                )
                #print("🎯 close_cart_and_create_order completado exitosamente")
                
                # Serializar respuesta
                response_data = {
                    'closed_cart': {
                        'cart_uuid': str(result['closed_cart'].cart_uuid),
                        'closed_at': result['closed_cart'].closed_at.isoformat() if result['closed_cart'].closed_at else None,
                        'total_items': result['closed_cart'].total_items,
                        'total_price': str(result['closed_cart'].total_price),
                        'is_active': result['closed_cart'].is_active
                    },
                    'order': {
                        'order_uuid': str(result['order'].order_uuid),
                        'status': result['order'].status,
                        'total_items': result['order'].total_items,
                        'total_price': str(result['order'].total_price),
                        'status_display': result['order'].get_status_display()
                    },
                    'new_cart': {
                        'cart_uuid': str(result['new_cart'].cart_uuid),
                        'is_active': result['new_cart'].is_active,
                        'total_items': result['new_cart'].total_items,
                        'total_price': str(result['new_cart'].total_price)
                    },
                    'message': 'Carrito cerrado exitosamente y orden creada. Nuevo carrito activo disponible.'
                }
                
                #print("🎯 Enviando respuesta exitosa")
                return Response(response_data, status=status.HTTP_201_CREATED)
                
            except (DRFValidationError, ValidationError) as e:
                error_message = str(e)
                #print(f"❌ Error de validación: {error_message}")
                
                # Manejar errores específicos
                if "ya tiene una orden asociada" in error_message:
                    return Response(
                        {
                            'detail': 'Este carrito ya tiene una orden asociada. Se ha creado un nuevo carrito para usted.',
                            'error': error_message
                        },
                        status=status.HTTP_400_BAD_REQUEST
                    )
                else:
                    return Response(
                        {'detail': error_message},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                    
            except Exception as e:
                #print(f"❌ Error inesperado: {str(e)}")
                import traceback
                error_traceback = traceback.format_exc()
                #print(f"📝 Traceback: {error_traceback}")
                
                return Response(
                    {
                        'detail': 'Error interno del servidor al procesar la orden',
                        'error': str(e)
                    },
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )
        
        #(f"❌ Errores de serializer: {serializer.errors}")
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class CartAdminDetailView(APIView):
    """
    Vista para que administradores/supervisores puedan ver y eliminar carritos específicos.
    """
    permission_classes = [IsSupervisorOrAdmin]
    
    def get_object(self, cart_uuid):
        """
        Obtiene un carrito por UUID o devuelve 404.
        """
        try:
            return Cart.objects.select_related('user').prefetch_related('items__product').get(
                cart_uuid=cart_uuid,
                active=True
            )
        except Cart.DoesNotExist:
            raise NotFound("Carrito no encontrado")
    
    def get(self, request, cart_uuid):
        """
        Obtiene detalles completos de un carrito específico.
        """
        try:
            cart = self.get_object(cart_uuid)
            serializer = CartDetailSerializer(cart)
            return Response(serializer.data)
        except NotFound as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            #print(f"Error en CartAdminDetailView GET: {str(e)}")
            return Response(
                {"error": "Error interno del servidor"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    def delete(self, request, cart_uuid):
        """
        Elimina permanentemente un carrito (hard delete).
        Solo para administradores/supervisores.
        """
        try:
            cart = self.get_object(cart_uuid)
            
            # Guardar información para el response
            cart_info = {
                'cart_uuid': str(cart.cart_uuid),
                'user': cart.user.username if cart.user else 'Anónimo',
                'total_items': cart.total_items,
                'total_price': str(cart.total_price)
            }
            
            # Hard delete del carrito y sus items
            cart.hard_delete()
            
            return Response(
                {
                    "success": True,
                    "message": "Carrito eliminado permanentemente",
                    "deleted_cart": cart_info
                },
                status=status.HTTP_200_OK
            )
            
        except NotFound as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            #print(f"Error en CartAdminDetailView DELETE: {str(e)}")
            return Response(
                {"error": "Error al eliminar el carrito"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

class CartBulkDeleteView(APIView):
    """
    Vista para eliminar múltiples carritos en lote.
    Solo para administradores/supervisores.
    """
    permission_classes = [IsSupervisorOrAdmin]
    
    def post(self, request):
        """
        Elimina múltiples carritos por sus UUIDs.
        """
        try:
            cart_uuids = request.data.get('cart_uuids', [])
            
            if not cart_uuids:
                return Response(
                    {"error": "Se requiere la lista de cart_uuids"},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Validar que todos los UUIDs sean válidos
            valid_uuids = []
            invalid_uuids = []
            
            for cart_uuid in cart_uuids:
                try:
                    # Validar que sea un UUID válido
                    uuid.UUID(str(cart_uuid))  # ← Asegurarse de convertir a string
                    valid_uuids.append(cart_uuid)
                except (ValueError, AttributeError, TypeError):
                    invalid_uuids.append(cart_uuid)
            
            if invalid_uuids:
                return Response(
                    {
                        "error": "Algunos UUIDs no son válidos",
                        "invalid_uuids": invalid_uuids
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Buscar los carritos
            carts = Cart.objects.filter(
                cart_uuid__in=valid_uuids,
                active=True
            )
            
            found_uuids = list(carts.values_list('cart_uuid', flat=True))
            not_found_uuids = list(set(valid_uuids) - set(found_uuids))
            
            # Eliminar los carritos encontrados
            deleted_count = 0
            deleted_carts_info = []
            
            for cart in carts:
                cart_info = {
                    'cart_uuid': str(cart.cart_uuid),
                    'user': cart.user.username if cart.user else 'Anónimo',
                    'total_items': cart.total_items,
                    'total_price': str(cart.total_price)
                }
                cart.hard_delete()
                deleted_count += 1
                deleted_carts_info.append(cart_info)
            
            response_data = {
                "success": True,
                "message": f"Se eliminaron {deleted_count} carritos",
                "deleted_carts": deleted_carts_info
            }
            
            if not_found_uuids:
                response_data["not_found_uuids"] = [str(uuid) for uuid in not_found_uuids]
            
            if deleted_count == 0:
                return Response(
                    {"error": "No se encontraron carritos para eliminar"},
                    status=status.HTTP_404_NOT_FOUND
                )
            
            return Response(response_data, status=status.HTTP_200_OK)
            
        except Exception as e:
            import traceback
            return Response(
                {"error": "Error al eliminar los carritos"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
            
class CartItemUpdatePriceView(APIView):
    """
    Vista específica para actualizar el precio de un item existente en el carrito
    SOLO para vendedor ejecutivo
    """
    permission_classes = [CartPermissions]
    
    def put(self, request, bar_code):
        """
        Actualiza el precio de un item existente en el carrito
        SOLO vendedor ejecutivo puede usar este endpoint
        """
        # ✅ VERIFICACIÓN INMEDIATA: Solo vendedor ejecutivo puede acceder
        if request.user.role != 'vendedor_ejecutivo':
            return Response(
                {
                    "error": "No tiene permisos para modificar precios. Solo el vendedor ejecutivo puede modificar precios.",
                    "your_role": request.user.role,
                    "required_role": "vendedor_ejecutivo"
                },
                status=status.HTTP_403_FORBIDDEN
            )
        
        try:
            from apps.product.models import Product
            from decimal import Decimal
            
            # Obtener el producto
            try:
                product = Product.objects.get(bar_code=bar_code, active=True)
            except Product.DoesNotExist:
                return Response(
                    {"error": "Producto no encontrado"}, 
                    status=status.HTTP_404_NOT_FOUND
                )
            
            # Obtener el carrito actual
            cart = CartService.get_current_cart(request)
            
            # Buscar el item en el carrito
            try:
                cart_item = cart.items.get(product=product)
            except CartItem.DoesNotExist:
                return Response(
                    {"error": "Producto no encontrado en el carrito"}, 
                    status=status.HTTP_404_NOT_FOUND
                )
            
            # Obtener nuevo precio del request
            new_price = request.data.get('new_price')
            if new_price is None:
                return Response(
                    {"error": "El campo 'new_price' es requerido"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Validar y convertir el nuevo precio
            try:
                new_price = Decimal(str(new_price))
            except (ValueError, TypeError):
                return Response(
                    {"error": "El precio no es válido"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Validar rangos de precio
            retail_price = product.retail_price
            max_discount = Decimal('0.10')  # 10%
            max_increase = Decimal('1.40')  # 40%
            
            min_allowed = retail_price * (1 - max_discount)
            max_allowed = retail_price * max_increase
            
            if new_price < min_allowed:
                return Response(
                    {
                        "error": f"El precio no puede ser menor a {min_allowed:.2f} (máximo {max_discount*100}% de descuento)",
                        "min_allowed": str(min_allowed),
                        "retail_price": str(retail_price)
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            if new_price > max_allowed:
                return Response(
                    {
                        "error": f"El precio no puede ser mayor a {max_allowed:.2f} (máximo {max_increase*100}% de aumento)",
                        "max_allowed": str(max_allowed),
                        "retail_price": str(retail_price)
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Actualizar el precio del item
            old_price = cart_item.unit_price
            cart_item.unit_price = new_price
            cart_item.user_modification = request.user
            cart_item.save()
            
            # Actualizar totales del carrito
            cart.update_totals()
            
            response_data = {
                'success': True,
                'message': f'Precio actualizado para {product.name}',
                'price_info': {
                    'old_price': str(old_price),
                    'new_price': str(new_price),
                    'retail_price': str(retail_price),
                    'modified_by': request.user.username,
                    'modification_date': cart_item.update_date.isoformat()
                },
                'cart_item': CartItemSerializer(cart_item).data
            }
            
            return Response(response_data)
            
        except Exception as e:
            #print(f"❌ Error en CartItemUpdatePriceView: {str(e)}")
            import traceback
            #print(f"📝 Traceback: {traceback.format_exc()}")
            return Response(
                {"error": "Error interno del servidor"}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

class CartStatusCheckView(APIView):
    """Verifica el estado REAL del carrito"""
    permission_classes = [CartPermissions]
    
    def get(self, request):
        from apps.cart.models import Cart
        
        user = request.user
        #print(f"🔍 Status check para: {user.username}")
        
        # Obtener TODOS los carritos del usuario
        all_carts = Cart.objects.filter(user=user).order_by('-creation_date')
        
        current_cart = None
        problematic_carts = []
        
        for cart in all_carts:
            has_order = hasattr(cart, 'order') and cart.order is not None
            is_problematic = has_order and cart.is_active
            
            if is_problematic:
                problematic_carts.append(cart)
                #print(f"🚨 CARRITO PROBLEMÁTICO: {cart.cart_uuid}")
            
            if cart.is_active and not has_order and not current_cart:
                current_cart = cart
        
        # Si no hay carrito activo válido, crear uno
        if not current_cart:
            #print(f"🛒 Creando nuevo carrito para {user.username}")
            current_cart = Cart.objects.create(user=user, is_active=True)
        
        # Información detallada
        response_data = {
            'current_cart': {
                'cart_uuid': str(current_cart.cart_uuid),
                'is_active': current_cart.is_active,
                'has_order': hasattr(current_cart, 'order') and current_cart.order is not None,
                'order_uuid': str(current_cart.order.order_uuid) if hasattr(current_cart, 'order') else None,
            },
            'problematic_carts_count': len(problematic_carts),
            'problematic_carts': [
                {
                    'cart_uuid': str(pc.cart_uuid),
                    'order_uuid': str(pc.order.order_uuid) if hasattr(pc, 'order') else None
                } for pc in problematic_carts
            ],
            'total_user_carts': all_carts.count(),
            'message': f'✅ Estado correcto' if len(problematic_carts) == 0 else f'🚨 {len(problematic_carts)} carritos problemáticos'
        }
        
        return Response(response_data)
