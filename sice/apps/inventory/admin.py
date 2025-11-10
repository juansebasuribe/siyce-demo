# apps/inventory/admin.py
from django.contrib import admin
from .models import InventoryItem
from .models import InventoryMovement
from .models import InventoryReturn
from .models import StockAlert

@admin.register(InventoryItem)
class InventoryItemAdmin(admin.ModelAdmin):
    list_display = ['product', 'location', 'quantity', 'min_quantity', 'max_quantity', 'needs_restock', 'overstock']
    list_filter = ['location']
    search_fields = ['product__name', 'location__name']
    readonly_fields = ['needs_restock', 'overstock']

@admin.register(InventoryMovement)
class InventoryMovementAdmin(admin.ModelAdmin):
    list_display = ['product', 'movement_type', 'quantity', 'from_location', 'to_location']
    list_filter = ['movement_type']
    search_fields = ['product__name', 'reference_number']

@admin.register(InventoryReturn)
class InventoryReturnAdmin(admin.ModelAdmin):
    list_display = ['product', 'quantity', 'reason', 'from_location', 'to_location']
    list_filter = ['reason']
    search_fields = ['product__name', 'reason_details']

@admin.register(StockAlert)
class StockAlertAdmin(admin.ModelAdmin):
    list_display = ['inventory_item', 'alert_type', 'is_resolved']
    list_filter = ['alert_type', 'is_resolved']
    search_fields = ['inventory_item__product__name']
    actions = ['mark_as_resolved']

    def mark_as_resolved(self, request, queryset):
        queryset.update(is_resolved=True)
    mark_as_resolved.short_description = "Marcar como resueltas"