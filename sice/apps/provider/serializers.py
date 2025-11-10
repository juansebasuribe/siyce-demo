from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from apps.provider.models import Provider

class SerializerProvider(serializers.ModelSerializer):
    contact_information = serializers.ReadOnlyField()
    banking_information = serializers.ReadOnlyField()
    can_delete = serializers.SerializerMethodField()
    
    class Meta:
        model = Provider
        exclude = ['created_by', 'updated_by']
        read_only_fields = ['creation_date', 'update_date', 'active']
        extra_kwargs = {
            'identification_number': {
                'error_messages': {
                    'unique': _('Ya existe un proveedor con este número de identificación')
                }
            },
            'rating': {
                'error_messages': {
                    'invalid': 'La calificación debe ser un número entero',
                    'max_value': 'La calificación no puede ser mayor a 5',
                    'min_value': 'La calificación no puede ser menor a 1'
                }
            }
        }

    def get_can_delete(self, obj):
        """Determina si el proveedor puede ser eliminado"""
        return not obj.products.filter(active=True).exists() if hasattr(obj, 'products') else True

    def validate_identification_number(self, value):
        """
        Validar que el número de identificación sea único
        considerando el tipo de identificación
        """
        identification_type = self.initial_data.get('identification_type')
        instance = getattr(self, 'instance', None)
        
        if identification_type:
            queryset = Provider.objects.filter(
                identification_type=identification_type,
                identification_number=value,
                active=True  # Solo verificar entre registros activos
            )
            
            if instance:
                queryset = queryset.exclude(pk=instance.pk)
                
            if queryset.exists():
                raise serializers.ValidationError(
                    "Ya existe un proveedor activo con este tipo y número de identificación"
                )
        
        return value

    def validate_rating(self, value):
        """Validar que la calificación esté entre 0 y 5"""
        if value < 0 or value > 5:
            raise serializers.ValidationError("La calificación debe estar entre 0 y 5")
        return value

    def validate(self, data):
        """Validaciones cruzadas entre campos"""
        # Validar que si hay información bancaria, esté completa
        bank_fields = ['bank', 'account_type', 'account_number']
        has_some_bank_data = any(data.get(field) for field in bank_fields)
        has_all_bank_data = all(data.get(field) for field in bank_fields)
        
        if has_some_bank_data and not has_all_bank_data:
            raise serializers.ValidationError({
                'bank': "Si proporciona información bancaria, debe completar todos los campos: banco, tipo de cuenta y número de cuenta"
            })
        
        return data

    def create(self, validated_data):
        # Obtener el usuario del contexto
        user = self.context.get('user')
        if user and user.is_authenticated:
            validated_data['created_by'] = user
            validated_data['updated_by'] = user
        return super().create(validated_data)

    def update(self, instance, validated_data):
        user = self.context.get('user')
        if user and user.is_authenticated:
            validated_data['updated_by'] = user
        return super().update(instance, validated_data)
    
