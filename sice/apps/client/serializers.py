from rest_framework import serializers
from django.utils.translation import gettext_lazy as _

from apps.client.models import Client, Address
from apps.client.services import ClientService


class AddressSerializer(serializers.ModelSerializer):
    """Serializer para direcciones."""
    class Meta:
        model = Address
        fields = [
            'id', 'address_line1', 'address_line2', 'city', 'state',
            'postal_code', 'country', 'is_default', 'address_type'
        ]
        read_only_fields = ['id']


class ClientSerializer(serializers.ModelSerializer):
    """Serializer completo para clientes."""
    addresses = AddressSerializer(many=True, read_only=True)
    full_name = serializers.CharField(source='get_full_name', read_only=True)
    has_credit = serializers.BooleanField(read_only=True)
    total_debt = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    available_credit = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    # Campos de auditoría
    created_by = serializers.PrimaryKeyRelatedField(read_only=True)
    updated_by = serializers.PrimaryKeyRelatedField(read_only=True)

    # Permisos (se llenan en contexto)
    can_modify = serializers.SerializerMethodField()

    class Meta:
        model = Client
        fields = [
            'id', 'email', 'phone', 'client_type', 'is_active',
            'credit_limit', 'payment_terms',
            'first_name', 'last_name', 'company_name', 'tax_id', 'notes',
            'full_name', 'has_credit', 'total_debt', 'available_credit',
            'addresses', 'creation_date', 'update_date', 'created_by', 'updated_by',
            'can_modify',
        ]
        read_only_fields = ['creation_date', 'update_date', 'created_by', 'updated_by']
        extra_kwargs = {
            'email': {'required': True},
            'phone': {'required': True},
            'client_type': {'required': True},
            'tax_id': {'required': True},  # Validado en el modelo
        }

    def get_can_modify(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return ClientService.can_modify_client(request.user)
        return False

    def validate_email(self, value):
        """Validar que el email sea único, excluyendo el actual si es update."""
        if self.instance:
            if Client.objects.filter(email=value).exclude(pk=self.instance.pk).exists():
                raise serializers.ValidationError(_("Ya existe un cliente con este correo."))
        else:
            if Client.objects.filter(email=value).exists():
                raise serializers.ValidationError(_("Ya existe un cliente con este correo."))
        return value

    def validate_tax_id(self, value):
        """Validar que el tax_id sea único."""
        if self.instance:
            if Client.objects.filter(tax_id=value).exclude(pk=self.instance.pk).exists():
                raise serializers.ValidationError(_("Ya existe un cliente con este NIT/Cédula."))
        else:
            if Client.objects.filter(tax_id=value).exists():
                raise serializers.ValidationError(_("Ya existe un cliente con este NIT/Cédula."))
        return value

    def create(self, validated_data):
        user = self.context.get('request').user
        if user.is_authenticated:
            validated_data['created_by'] = user
            validated_data['updated_by'] = user
        return super().create(validated_data)

    def update(self, instance, validated_data):
        user = self.context.get('request').user
        if user.is_authenticated:
            validated_data['updated_by'] = user
        return super().update(instance, validated_data)


class ClientSimpleSerializer(serializers.ModelSerializer):
    """Serializer ligero para listados."""
    full_name = serializers.CharField(source='get_full_name', read_only=True)

    class Meta:
        model = Client
        fields = [
            'id', 'full_name', 'email', 'phone', 'tax_id',
            'client_type', 'is_active', 'credit_limit', 'total_debt'
        ]
        read_only_fields = ['total_debt']