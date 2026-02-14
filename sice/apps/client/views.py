from django.db.models import Q
from django_filters.rest_framework import DjangoFilterBackend
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils.translation import gettext_lazy as _
from rest_framework import generics, status
from rest_framework.filters import SearchFilter, OrderingFilter
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.client.models import Client, Address
from apps.client.serializers import ClientSerializer, ClientSimpleSerializer, AddressSerializer
from apps.user.permissions import IsEditor 
from apps.utils.pagination import CustomPagination


class ClientListCreateView(generics.ListCreateAPIView):
    """
    Listar y crear clientes.
    """
    permission_classes = [IsEditor]
    pagination_class = CustomPagination
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['client_type', 'is_active']
    search_fields = ['full_search_name', 'email', 'phone', 'tax_id']
    ordering_fields = ['full_search_name', 'creation_date']
    ordering = ['full_search_name']

    def get_serializer_class(self):
        # Usar serializer completo para escritura, y simple para listado (rol)
        if self.request.method == 'POST':
            return ClientSerializer
        # Para GET, si es administrador/supervisor, usar completo; si no, simple
        if self.request.user.is_authenticated and hasattr(self.request.user, 'profile'):
            profile = self.request.user.profile
            if profile.is_administrator or profile.is_supervisor:
                return ClientSerializer
        return ClientSimpleSerializer

    def get_queryset(self):
        return Client.objects.filter(is_active=True).prefetch_related('addresses')

    def perform_create(self, serializer):
        serializer.save()


class ClientDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [IsEditor]  # Ajusta según tu permiso actual
    queryset = Client.objects.all()
    serializer_class = ClientSerializer

    def get_object(self):
        identifier = self.kwargs['identifier']
        # Intentar buscar por pk si el identifier es un número
        if identifier.isdigit():
            # get_object_or_404 lanza Http404 si no existe
            return get_object_or_404(Client, pk=int(identifier))
        # Si no es numérico, buscar por tax_id (debe ser único)
        return get_object_or_404(Client, tax_id=identifier)

    def get_serializer_class(self):
        # En detalle, si el usuario no es admin, usar simple
        if self.request.method == 'GET':
            if self.request.user.is_authenticated and hasattr(self.request.user, 'profile'):
                profile = self.request.user.profile
                if profile.is_administrator or profile.is_supervisor:
                    return ClientSerializer
            return ClientSimpleSerializer
        return ClientSerializer

    def perform_destroy(self, instance):
        # Soft delete: desactivar en lugar de eliminar
        instance.is_active = False
        instance.save()


class ClientActivateView(APIView):
    permission_classes = [IsEditor]

    def post(self, request, identifier):
        # Intentar obtener el cliente por ID o por tax_id
        try:
            if identifier.isdigit():
                # Si es solo dígitos, buscar por ID numérico
                client = get_object_or_404(Client, pk=int(identifier))
            else:
                # Si contiene otros caracteres, buscar por tax_id exacto
                client = get_object_or_404(Client, tax_id=identifier)
        except Http404:
            print("Cliente no encontrado con identifier:", identifier)
            return Response(
                {'error': _('Cliente no encontrado.')},
                status=status.HTTP_404_NOT_FOUND
            )

        if client.is_active:
            return Response(
                {'message': _('El cliente ya está activo.')},
                status=status.HTTP_200_OK
            )
        
        client.is_active = True
        client.save()
        return Response(
            {'message': _('Cliente activado exitosamente.')},
            status=status.HTTP_200_OK
        )


class ClientAddressListView(generics.ListCreateAPIView):
    permission_classes = [IsEditor]
    serializer_class = AddressSerializer

    def get_client(self):
        identifier = self.kwargs['client_identifier']
        if identifier.isdigit():
            return get_object_or_404(Client, pk=int(identifier))
        else:
            return get_object_or_404(Client, tax_id=identifier)

    def get_queryset(self):
        client = self.get_client()
        return Address.objects.filter(client=client)

    def perform_create(self, serializer):
        client = self.get_client()
        serializer.save(client=client)


class ClientAddressDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [IsEditor]
    serializer_class = AddressSerializer

    def get_client(self):
        identifier = self.kwargs['client_identifier']
        if identifier.isdigit():
            return get_object_or_404(Client, pk=int(identifier))
        else:
            return get_object_or_404(Client, tax_id=identifier)

    def get_queryset(self):
        client = self.get_client()
        return Address.objects.filter(client=client)


class ClientCreditInfoView(APIView):
    """
    Información de crédito de un cliente (búsqueda por ID o tax_id).
    """
    permission_classes = [IsEditor]

    def get(self, request, identifier):
        try:
            if identifier.isdigit():
                client = get_object_or_404(Client, pk=int(identifier))
            else:
                client = get_object_or_404(Client, tax_id=identifier)
        except Http404:
            return Response(
                {'error': _('Cliente no encontrado.')},
                status=status.HTTP_404_NOT_FOUND
            )

        data = {
            'credit_limit': float(client.credit_limit),
            'total_debt': float(client.total_debt),
            'available_credit': float(client.available_credit),
            'payment_terms': client.payment_terms,
            'has_credit': client.has_credit,
        }
        return Response(data)