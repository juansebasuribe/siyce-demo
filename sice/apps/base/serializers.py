from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import ModeloBase

User = get_user_model()

class ModeloBaseSerializer(serializers.ModelSerializer):
    """
    Serializer base para modelos que heredan de ModeloBase.
    Incluye los campos de auditoría comunes.
    """
    
    # Campos de solo lectura para la auditoría
    created_by = serializers.SlugRelatedField(
        slug_field='username',
        queryset=User.objects.all(),
        required=False,
        allow_null=True
    )
    
    updated_by = serializers.SlugRelatedField(
        slug_field='username',
        queryset=User.objects.all(),
        required=False,
        allow_null=True
    )
    
    creation_date = serializers.DateTimeField(read_only=True)
    update_date = serializers.DateTimeField(read_only=True)
    active = serializers.BooleanField(default=True, required=False)
    
    class Meta:
        model = ModeloBase
        fields = [
            'id', 
            'created_by', 
            'updated_by', 
            'creation_date', 
            'update_date', 
            'active'
        ]
        abstract = True
    
    def create(self, validated_data):
        """
        Sobrescribir el método create para asignar automáticamente
        el usuario que crea el objeto.
        """
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            validated_data['created_by'] = request.user
            validated_data['updated_by'] = request.user
        
        return super().create(validated_data)
    
    def update(self, instance, validated_data):
        """
        Sobrescribir el método update para asignar automáticamente
        el usuario que actualiza el objeto.
        """
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            validated_data['updated_by'] = request.user
        
        return super().update(instance, validated_data)
    

