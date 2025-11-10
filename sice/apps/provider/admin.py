from django.contrib import admin

from apps.provider.models import Provider

class ProviderAdmin(admin.ModelAdmin):
    
    list_display = ('id', 'name', 'identification_number', 'phone_number', 'email', 'contact', 'rating')
    list_display_links = ('id', 'name', 'identification_number', 'phone_number', 'email')
    search_fields = ('id', 'name', 'identification_number', 'phone_number', 'email', 'contact', 'rating', 'is_active')
    list_per_page = 25


admin.site.register(Provider, ProviderAdmin)