from rest_framework import serializers
from django.utils.translation import gettext_lazy as _

from apps.category.models import Category

class CategorySerializer(serializers.ModelSerializer):
    level = serializers.ReadOnlyField()
    is_category_root = serializers.ReadOnlyField()
    subcategories_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Category
        exclude = ['created_by', 'updated_by']
        read_only_fields = ['creation_date', 'update_date', 'active']
        extra_kwargs = {
            'name': {
                'error_messages': {
                    'unique': _('Ya existe una categoría con este nombre')
                }
            }
        }
        
    def get_subcategories_count(self, obj):
        """Devuelve el número de subcategorías activas"""
        return obj.subcategories.filter(active=True).count()

    def validate_name(self, value):
        """
        Validar que el nombre sea único (ignorando mayúsculas/minúsculas)
        """
        instance = getattr(self, 'instance', None)
        queryset = Category.objects.filter(name__iexact=value, active=True)
        
        if instance:
            queryset = queryset.exclude(pk=instance.pk)
            
        if queryset.exists():
            raise serializers.ValidationError("Ya existe una categoría activa con este nombre")
        
        return value

    def validate_parent(self, value):
        """
        Validar que la categoría padre esté activa
        y evitar referencias circulares
        """
        if value:
            # Verificar que la categoría padre esté activa
            if not value.active:
                raise serializers.ValidationError("La categoría padre debe estar activa")
            
            # Evitar que una categoría sea padre de sí misma
            instance = getattr(self, 'instance', None)
            if instance and instance.pk == value.pk:
                raise serializers.ValidationError("Una categoría no puede ser padre de sí misma")
            
            # Verificar que no se cree una jerarquía circular
            if instance:
                current = value
                while current:
                    if current.pk == instance.pk:
                        raise serializers.ValidationError("No se puede crear una jerarquía circular")
                    current = current.parent
        
        return value

    def create(self, validated_data):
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
        

class InactiveCategorySerializer(serializers.ModelSerializer):
    level = serializers.ReadOnlyField()
    is_category_root = serializers.ReadOnlyField()
    subcategories_count = serializers.SerializerMethodField()
    deleted_by = serializers.CharField(source='updated_by.username', read_only=True)
    deletion_date = serializers.DateTimeField(source='update_date', read_only=True)
    can_restore = serializers.SerializerMethodField()
    
    class Meta:
        model = Category
        fields = [
            'id', 'name', 'description', 'parent', 'order', 'image',
            'creation_date', 'update_date', 'level', 'is_category_root',
            'subcategories_count', 'deleted_by', 'deletion_date', 'can_restore'
        ]
        read_only_fields = ['creation_date', 'update_date']

    def get_subcategories_count(self, obj):
        """Devuelve el número de subcategorías (activas e inactivas)"""
        return obj.subcategories.count()

    def get_can_restore(self, obj):
        """Determina si la categoría puede ser restaurada"""
        # Verificar si la categoría padre está activa (si existe)
        if obj.parent and not obj.parent.active:
            return False
        return True


class CategoryTreeSerializer(serializers.ModelSerializer):
    subcategories = serializers.SerializerMethodField()
    level = serializers.ReadOnlyField()
    is_category_root = serializers.ReadOnlyField()
    subcategories_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Category
        fields = [
            'id', 'name', 'description', 'order', 'image',
            'creation_date', 'update_date', 'subcategories',
            'level', 'is_category_root', 'subcategories_count'
        ]
        read_only_fields = ['creation_date', 'update_date']
    
    def get_subcategories(self, obj):
        """
        Obtiene las subcategorías activas serializadas con control de profundidad
        """
        # Obtener parámetros de profundidad del contexto
        max_depth = self.context.get('max_depth', 3)
        current_depth = self.context.get('current_depth', 0)
        
        # Verificar si hemos alcanzado la profundidad máxima
        if current_depth >= max_depth:
            return []
        
        # Obtener subcategorías activas
        # Usar subcategorías precargadas si están disponibles
        if hasattr(obj, '_prefetched_objects_cache') and 'subcategories' in obj._prefetched_objects_cache:
            # Usar las subcategorías precargadas
            subcategories = obj._prefetched_objects_cache['subcategories']
            # Filtrar por active (por si acaso)
            active_subcategories = [sc for sc in subcategories if sc.active]
        else:
            # Si no están precargadas, hacer la consulta
            active_subcategories = obj.subcategories.filter(active=True)
        
        return CategoryTreeSerializer(
            active_subcategories, 
            many=True,
            context={
                'max_depth': max_depth,
                'current_depth': current_depth + 1
            }
        ).data

    def get_subcategories_count(self, obj):
        """
        Devuelve el número de subcategorías activas
        """
        # Usar subcategorías precargadas si están disponibles
        if hasattr(obj, '_prefetched_objects_cache') and 'subcategories' in obj._prefetched_objects_cache:
            subcategories = obj._prefetched_objects_cache['subcategories']
            return len([sc for sc in subcategories if sc.active])
        
        # Si no están precargadas, hacer la consulta
        return obj.subcategories.filter(active=True).count()