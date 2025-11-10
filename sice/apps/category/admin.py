from django.contrib import admin

from apps.category.models import Category

class CategoryAdmin(admin.ModelAdmin):
    
    list_display = ('name', 'order', 'is_category_root', 'level', 'creation_date')
    list_display_links = ('name', 'is_category_root', 'level')
    search_fields = ('name', 'order', 'is_category_root', 'level')
    list_per_page = 25


admin.site.register(Category, CategoryAdmin)