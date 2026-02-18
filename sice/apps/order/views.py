from django.http import Http404
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.pagination import PageNumberPagination
from django.core.exceptions import ValidationError
from django.db.models import Q, Sum
from django.utils import timezone
from datetime import timedelta

from apps.order.services.pdf_service import OrderPDFService
from apps.order.models import Order, OrderStatus, OrderHistory
from apps.order.serializers import (
    OrderSerializer, OrderCreateSerializer, OrderDetailSerializer, 
    OrderStatusUpdateSerializer, AccountReceivableOrderSerializer
)
from apps.order.services.services import OrderService, OrderValidationService
from apps.user.permissions import IsSupervisorOrAdmin
from apps.user.permissions import IsSellerOrHigher


class OrderPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 200


class OrderListCreateView(APIView):
    """View para listar y crear órdenes"""
    permission_classes = [IsAuthenticated, IsSellerOrHigher]

    def get(self, request):
        order_service = OrderService()
        user = request.user

        profile = getattr(user, 'profile', None)
        is_staff_like = bool(getattr(user, 'is_staff', False))
        is_supervisor = bool(getattr(profile, 'is_supervisor', False))
        is_admin = bool(getattr(profile, 'is_administrator', False))
        is_editor = bool(getattr(profile, 'is_editor', False))

        if is_staff_like or is_supervisor or is_admin or is_editor:
            qs = Order.objects.all()
        else:
            qs = Order.objects.filter(seller=user)

        status_param = request.query_params.get('status')
        seller_id = request.query_params.get('seller')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        if status_param:
            qs = qs.filter(status=status_param.upper())
        if seller_id and (is_staff_like or is_supervisor or is_admin or is_editor):
            qs = qs.filter(seller_id=seller_id)
        if date_from:
            qs = qs.filter(creation_date__date__gte=date_from)
        if date_to:
            qs = qs.filter(creation_date__date__lte=date_to)

        qs = qs.order_by('-creation_date')

        paginator = OrderPagination()
        result_page = paginator.paginate_queryset(qs, request)
        serializer = OrderSerializer(result_page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request):
        """Crear una orden desde el carrito"""
        
        #print(f"✅ Request data: {request.data}")  # Debug
        #print(f"✅ User: {request.user}")  # Debug
        serializer = OrderCreateSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            order = serializer.save()
            response_serializer = OrderDetailSerializer(order)
            return Response(response_serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class OrderDetailView(APIView):
    """View para detalle, actualizar y cancelar una orden específica"""
    permission_classes = [IsAuthenticated]  # ✅ Cambiar a IsAuthenticated para mayor flexibilidad

    def get_object(self, order_uuid):
        """Obtener la orden por UUID con optimización de consultas"""
        order_service = OrderService()
        order = order_service.get_order_details(order_uuid)
        
        if not order:
            raise Http404("Orden no encontrada")
        
        return order

    def get(self, request, order_uuid):
        """Obtener detalle de una orden"""
        try:
            #print(f"🔍 Solicitando detalle de orden: {order_uuid}")
            
            order = self.get_object(order_uuid)

            # ✅ VERIFICACIÓN MEJORADA: Permitir al seller, staff, o usuarios con rol editor
            if (order.seller != request.user and 
                not request.user.is_staff and 
                not self._is_editor_user(request.user)):
                #print(f"⛔ Usuario {request.user.username} no tiene permisos para ver orden {order_uuid}")
                return Response(
                    {"detail": "No tienes permiso para ver esta orden."},
                    status=status.HTTP_403_FORBIDDEN
                )

            serializer = OrderDetailSerializer(order)
            #print(f"✅ Detalles de orden {order_uuid} enviados exitosamente")
            return Response(serializer.data)

        except Http404:
            #print(f"❌ Orden no encontrada: {order_uuid}")
            return Response(
                {"detail": "Orden no encontrada."}, 
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            #print(f"❌ Error inesperado: {str(e)}")
            return Response(
                {"detail": "Error interno del servidor."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def patch(self, request, order_uuid):
        """Actualizar el estado de una orden (parcial)"""
        try:
            #print(f"Actualizando orden: {order_uuid}")
            #print(f"Datos recibidos: {request.data}")

            order_service = OrderService()
            order = self.get_object(order_uuid)

            profile = getattr(request.user, 'profile', None)
            role = (getattr(profile, 'role', '') or '').lower()
            is_staff_like = bool(getattr(request.user, 'is_staff', False))
            is_superuser = bool(getattr(request.user, 'is_superuser', False))
            is_supervisor = bool(getattr(profile, 'is_supervisor', False) or role == 'supervisor')
            is_admin = role in ['administrator', 'manager']
            is_editor = self._is_editor_user(request.user)
            is_owner = order.seller == request.user

            if not (is_owner or is_staff_like or is_supervisor or is_admin or is_editor or is_superuser):
                #print(f"Usuario {request.user.username} no tiene permisos para actualizar orden {order_uuid}")
                return Response(
                    {"detail": "No tienes permiso para actualizar esta orden."},
                    status=status.HTTP_403_FORBIDDEN
                )

            serializer = OrderStatusUpdateSerializer(
                data=request.data,
                context={'order': order}
            )

            if not serializer.is_valid():
                #print(f"Errores de validacion: {serializer.errors}")
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

            new_status = serializer.validated_data['status']
            notes = serializer.validated_data.get('notes')
            normalized_status = str(new_status).upper()

            #print(f"Cambiando estado: {order.status} -> {normalized_status}")

            OrderValidationService.validate_order_transition(order.status, normalized_status)

            if normalized_status == OrderStatus.CONFIRMED:
                if not (is_supervisor or is_admin or is_staff_like or is_superuser):
                    return Response(
                        {"detail": "Solo supervisores o administradores pueden confirmar ordenes."},
                        status=status.HTTP_403_FORBIDDEN
                    )
                updated_order = order_service.confirm_order(order)
            elif normalized_status == OrderStatus.CANCELLED:
                if not (is_owner or is_supervisor or is_admin or is_staff_like or is_superuser):
                    return Response(
                        {"detail": "No tienes permiso para cancelar esta orden."},
                        status=status.HTTP_403_FORBIDDEN
                    )
                updated_order = order_service.cancel_order(order, reason=notes)
            else:
                updated_order = order_service.order_repository.update_order_status(
                    order=order,
                    new_status=normalized_status,
                    notes=notes
                )

            response_serializer = OrderDetailSerializer(updated_order)
            #print(f"Orden {order_uuid} actualizada exitosamente a {normalized_status}")
            return Response(response_serializer.data)

        except Http404:
            return Response(
                {"detail": "Orden no encontrada."},
                status=status.HTTP_404_NOT_FOUND
            )
        except ValidationError as ve:
            #print(f"Error de validacion: {ve}")
            return Response({"detail": str(ve)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            #print(f"Error inesperado: {str(e)}")
            return Response(
                {"detail": f"Error actualizando orden: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def _is_editor_user(self, user):
        """
        Verifica si el usuario tiene permisos de editor
        """
        # ✅ MÉTODO 1: Verificar por campo 'role' si existe
        if hasattr(user, 'role'):
            return user.role in ['editor', 'admin', 'supervisor']  # Ajusta según tus roles
        
        # ✅ MÉTODO 2: Verificar por grupos
        if hasattr(user, 'groups'):
            editor_groups = user.groups.filter(name__in=['editor', 'admin', 'supervisor'])
            if editor_groups.exists():
                return True
        
        # ✅ MÉTODO 3: Verificar por permisos Django
        if hasattr(user, 'has_perm'):
            if user.has_perm('order.change_order') or user.has_perm('order.edit_order'):
                return True
        
        # ✅ MÉTODO 4: Verificar por nombre de usuario
        editor_indicators = ['editor', 'admin', 'supervisor']
        username_lower = user.username.lower()
        if any(indicator in username_lower for indicator in editor_indicators):
            return True
        
        return False

class OrderCancelView(APIView):
    """View para cancelar una orden"""
    permission_classes = [IsAuthenticated, IsSellerOrHigher]

    def post(self, request, order_uuid):
        """Cancelar una orden"""
        order_service = OrderService()
        order = order_service.get_order_details(order_uuid)
        if not order:
            return Response(
                {"detail": "Orden no encontrada."}, 
                status=status.HTTP_404_NOT_FOUND
            )

        # Verificar que el usuario sea el seller de la orden
        if order.seller != request.user and not request.user.is_staff:
            return Response(
                {"detail": "No tienes permiso para cancelar esta orden."},
                status=status.HTTP_403_FORBIDDEN
            )

        try:
            reason = request.data.get('reason')
            cancelled_order = order_service.cancel_order(order, reason=reason)
            serializer = OrderDetailSerializer(cancelled_order)
            return Response(serializer.data)
        except Exception as e:
            return Response(
                {"detail": str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

class OrderSummaryView(APIView):
    """View para resumen de órdenes del usuario - VERSIÓN OPTIMIZADA"""
    permission_classes = [IsAuthenticated, IsSellerOrHigher]

    def get(self, request):
        """Obtener resumen de órdenes por estado - CON UNA SOLA CONSULTA"""
        from django.db.models import Count, Q
        from apps.order.models import Order, OrderStatus
        
        #print(f"📊 Generando resumen para usuario: {request.user.username}")

        profile = getattr(request.user, 'profile', None)
        is_staff_like = bool(getattr(request.user, 'is_staff', False))
        is_supervisor = bool(getattr(profile, 'is_supervisor', False))
        is_admin = bool(getattr(profile, 'is_administrator', False) or getattr(profile, 'role', '') == 'manager')
        is_editor = bool(getattr(profile, 'is_editor', False) or getattr(profile, 'role', '') == 'editor')

        if is_staff_like or is_supervisor or is_admin or is_editor:
            qs = Order.objects.all()
        else:
            qs = Order.objects.filter(seller=request.user)
        
        # Obtener conteos en una sola consulta para mejor performance
        orders_summary = qs.aggregate(
            total_orders=Count('id'),
            pending=Count('id', filter=Q(status=OrderStatus.PENDING)),
            confirmed=Count('id', filter=Q(status=OrderStatus.CONFIRMED)),
            processing=Count('id', filter=Q(status=OrderStatus.PROCESSING)),
            shipped=Count('id', filter=Q(status=OrderStatus.SHIPPED)),
            delivered=Count('id', filter=Q(status=OrderStatus.DELIVERED)),
            cancelled=Count('id', filter=Q(status=OrderStatus.CANCELLED)),
            refunded=Count('id', filter=Q(status=OrderStatus.REFUNDED)),
        )
        
        # Formatear respuesta
        summary = {
            'total_orders': orders_summary['total_orders'] or 0,
            'pending': orders_summary['pending'] or 0,
            'confirmed': orders_summary['confirmed'] or 0,
            'processing': orders_summary['processing'] or 0,
            'shipped': orders_summary['shipped'] or 0,
            'delivered': orders_summary['delivered'] or 0,
            'cancelled': orders_summary['cancelled'] or 0,
            'refunded': orders_summary['refunded'] or 0,
        }
        
        #print(f"✅ Resumen generado: {summary}")
        
        return Response(summary)

class OrderPDFView(APIView):
    """View para generar y mostrar PDF de una orden"""
    permission_classes = [IsAuthenticated, IsSellerOrHigher]

    def get_object(self, order_identifier):
        """Obtener la orden por UUID o ID"""
        order_service = OrderService()
        order = order_service.get_order_with_details(order_identifier)
        
        if not order:
            raise Http404("Orden no encontrada")
        
        return order

    def get(self, request, order_identifier):
        """Generar y mostrar PDF de la orden"""
        try:
            #print(f"📄 Generando PDF para orden: {order_identifier}")
            
            order = self.get_object(order_identifier)

            # Verificar permisos
            if order.seller != request.user and not request.user.is_staff:
                return Response(
                    {"detail": "No tienes permiso para ver esta orden."},
                    status=status.HTTP_403_FORBIDDEN
                )

            # CORRECCIÓN: Usar el servicio para generar el PDF
            order_service = OrderService()
            pdf_content = order_service.generate_order_pdf(order_identifier)
            
            # Crear respuesta usando el método estático
            response = OrderPDFService.create_pdf_response(order, pdf_content, download=False)
            
            #print(f"✅ PDF generado exitosamente para orden {order_identifier}")
            return response

        except Http404:
            return Response(
                {"detail": "Orden no encontrada."}, 
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            #print(f"❌ Error generando PDF: {str(e)}")
            return Response(
                {"detail": f"Error generando PDF: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

class OrderDownloadPDFView(OrderPDFView):
    """View para descargar PDF de una orden"""
    
    def get(self, request, order_identifier):
        """Descargar PDF de la orden"""
        try:
            #print(f"📥 Descargando PDF para orden: {order_identifier}")
            
            order = self.get_object(order_identifier)

            # Verificar permisos
            if order.seller != request.user and not request.user.is_staff:
                return Response(
                    {"detail": "No tienes permiso para descargar esta orden."},
                    status=status.HTTP_403_FORBIDDEN
                )

            # CORRECCIÓN: Usar el servicio para generar el PDF
            order_service = OrderService()
            pdf_content = order_service.generate_order_pdf(order_identifier)
            
            # Crear respuesta para descarga
            response = OrderPDFService.create_pdf_response(order, pdf_content, download=True)
            
            #print(f"✅ PDF descargado exitosamente para orden {order_identifier}")
            return response

        except Http404:
            return Response(
                {"detail": "Orden no encontrada."}, 
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            #print(f"❌ Error descargando PDF: {str(e)}")
            return Response(
                {"detail": f"Error descargando PDF: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

class AccountsReceivableView(APIView):
    permission_classes = [IsSupervisorOrAdmin]  # ajusta permisos

    def get_queryset(self):
        qs = Order.objects.filter(payment_type='credit', is_paid=False).select_related('client')
        client = self.request.query_params.get('client')
        if client:
            if client.isdigit():
                qs = qs.filter(client_id=int(client))
            else:
                qs = qs.filter(client__tax_id=client)
        return qs

    def get(self, request):
        qs = self.get_queryset()
        today = timezone.now().date()

        # Rangos de días de vencimiento
        ranges = [
            ('0-30', Q(due_date__gte=today - timedelta(days=30))),  # hasta 30 días de vencido
            ('31-60', Q(due_date__lt=today - timedelta(days=30), due_date__gte=today - timedelta(days=60))),
            ('61-90', Q(due_date__lt=today - timedelta(days=60), due_date__gte=today - timedelta(days=90))),
            ('91+', Q(due_date__lt=today - timedelta(days=90))),
        ]

        stats = {}
        for label, condition in ranges:
            filtered = qs.filter(condition)
            stats[label] = {
                'count': filtered.count(),
                'total': filtered.aggregate(total=Sum('total_amount'))['total'] or 0
            }

        # Paginación del listado detallado
        paginator = OrderPagination()
        page = paginator.paginate_queryset(qs, request)
        serializer = AccountReceivableOrderSerializer(page, many=True)
        return Response({
            'summary': stats,
            'orders': paginator.get_paginated_response(serializer.data).data
        })

class OrderMarkPaidView(APIView):
    """
    Marca una orden a crédito como pagada.
    Establece is_paid=True y paid_date a la fecha/hora actual.
    """
    permission_classes = [IsAuthenticated, IsSupervisorOrAdmin]  # Cambia según necesidad

    def post(self, request, order_identifier):
        order_service = OrderService()
        order = order_service.get_order_by_identifier(order_identifier)
        if not order:
            return Response(
                {"detail": "Orden no encontrada."},
                status=status.HTTP_404_NOT_FOUND
            )

        # Validaciones
        if order.payment_type != 'credit':
            return Response(
                {"detail": "Solo órdenes a crédito pueden ser marcadas como pagadas."},
                status=status.HTTP_400_BAD_REQUEST
            )
        if order.is_paid:
            return Response(
                {"detail": "La orden ya está marcada como pagada."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Actualizar
        order.is_paid = True
        order.paid_date = timezone.now()
        order.save(update_fields=['is_paid', 'paid_date', 'update_date'])

        # Registrar en historial (opcional)
        OrderHistory.objects.create(
            order=order,
            new_status=order.status,
            notes="Orden marcada como pagada."
        )

        serializer = OrderDetailSerializer(order)
        return Response(serializer.data, status=status.HTTP_200_OK)