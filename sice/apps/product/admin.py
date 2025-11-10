from django.contrib import admin
from django.utils import timezone

from apps.product.models import Product
from apps.product.models import ProductProviderRelationship


class ProductAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'bar_code', 'retail_price', 'category', 'active']
    list_display_links = ['id', 'name', 'bar_code']
    list_filter = ['category', 'active', 'creation_date']
    search_fields = ['name', 'bar_code', 'description']
    readonly_fields = ['creation_date', 'update_date', 'modification_date', 'changes']
    exclude = ['created_by', 'updated_by', 'user_modification']
    
    def save_model(self, request, obj, form, change):
        # Establecer el usuario que realiza la acción
        if not change:
            # Es una creación
            obj.created_by = request.user
            obj.updated_by = request.user
            obj.user_modification = request.user
            
            # Inicializar changes
            obj.changes = {
                'created': {
                    'date': obj.creation_date.isoformat() if obj.creation_date else timezone.now().isoformat(),
                    'user_id': request.user.id,
                    'user_email': request.user.email,
                    'action': 'created',
                    'details': 'Producto creado desde Admin'
                }
            }
        else:
            # Es una actualización
            obj.updated_by = request.user
            obj.user_modification = request.user
            
            # Registrar cambios
            changes = obj.changes or {}
            for field in form.changed_data:
                if field not in ['changes', 'creation_date', 'update_date', 'modification_date']:
                    old_value = form.initial.get(field, 'None')
                    new_value = form.cleaned_data.get(field, 'None')
                    
                    if field not in changes:
                        changes[field] = []
                    
                    changes[field].append({
                        'date': timezone.now().isoformat(),
                        'previous': old_value,
                        'new': new_value,
                        'user_id': request.user.id,
                        'user_email': request.user.email
                    })
            
            obj.changes = changes
        
        super().save_model(request, obj, form, change)


class ProductProviderRelationshipAdmin(admin.ModelAdmin):
    list_display = ['product', 'provider', 'cost_price', 'is_primary']
    list_filter = ['is_primary']
    search_fields = ['product__name', 'provider__name']
    
    
admin.site.register(Product, ProductAdmin)
admin.site.register(ProductProviderRelationship, ProductProviderRelationshipAdmin)