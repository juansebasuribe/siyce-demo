from django.contrib import admin

from apps.warehouse.models import Location

class LocationAdmin(admin.ModelAdmin):
    
    list_display = ('id', 'name', 'code', 'type', 'address', 'creation_date')
    list_display_links = ('id', 'name', 'code',)
    search_fields = ('id', 'name', 'code',)
    list_per_page = 25


admin.site.register(Location, LocationAdmin)