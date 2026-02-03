from rest_framework import serializers
from django.utils.translation import gettext_lazy as _

from apps.warehouse_roles.models import WarehouseRole
from apps.warehouse_roles.models import WarehouseAssignment

class WarehouseRoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = WarehouseRole
        fields = ['id', 'role_type', 'name', 'description']
        read_only_fields = ['id']


class WarehouseAssignmentSerializer(serializers.ModelSerializer):
    user_username = serializers.CharField(source='user.username', read_only=True)
    user_email = serializers.CharField(source='user.email', read_only=True)
    warehouse_details = serializers.SerializerMethodField()
    role_details = WarehouseRoleSerializer(source='role', read_only=True)
    assigned_by_username = serializers.CharField(source='assigned_by.username', read_only=True)
    
    class Meta:
        model = WarehouseAssignment
        fields = [
            'id', 'user', 'user_username', 'user_email',
            'warehouse', 'warehouse_details', 'role', 'role_details',
            'assigned_date', 'assigned_by', 'assigned_by_username', 'is_active'
        ]
        read_only_fields = ['id', 'assigned_date', 'assigned_by']
    
    def get_warehouse_details(self, obj):
        from apps.warehouse.serializers import LocationSimpleSerializer
        return LocationSimpleSerializer(obj.warehouse).data
    
    def validate(self, data):
        # Validación para evitar asignaciones duplicadas activas
        if self.instance is None:  # Solo en creación
            user = data.get('user')
            warehouse = data.get('warehouse')
            role = data.get('role')
            
            if user and warehouse and role:
                existing = WarehouseAssignment.objects.filter(
                    user=user,
                    warehouse=warehouse,
                    role=role,
                    is_active=True
                ).exists()
                
                if existing:
                    raise serializers.ValidationError(
                        _("Ya existe una asignación activa para este usuario, warehouse y rol")
                    )
        
        return data
    
    def create(self, validated_data):
        user = validated_data['user']
        warehouse = validated_data['warehouse']
        role = validated_data['role']

        existing = WarehouseAssignment.objects.filter(
            user=user,
            warehouse=warehouse,
            role=role,
            is_active=False
        ).first()

        if existing:
            existing.is_active = True
            existing.assigned_by = self.context['request'].user
            existing.save(update_fields=['is_active', 'assigned_by'])
            return existing

        validated_data['assigned_by'] = self.context['request'].user
        return super().create(validated_data)

    
