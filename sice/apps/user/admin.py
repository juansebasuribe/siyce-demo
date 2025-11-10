from django.contrib import admin
from django.contrib.auth import get_user_model

from apps.user.models import UserProfile

User = get_user_model()

class UserAdmin(admin.ModelAdmin):
    list_display = ('id', 'username', 'first_name', 'last_name', 'email', 'is_staff','is_superuser','is_active','last_login' )
    list_display_links = ('id', 'username', 'first_name', 'last_name', 'email', )
    search_fields = ('id', 'username', 'first_name', 'last_name', 'email','is_staff','is_superuser','is_active','last_login' )
    list_per_page = 25
    
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'role', 'username', 'name']
    list_filter = ['role']
    search_fields = ['user__username', 'user__first_name', 'user__last_name']
    list_per_page = 25
    
    def username(self, obj):
        return obj.user.username
    
    def name(self, obj):
        return obj.user.get_full_name()

admin.site.register(User, UserAdmin)
admin.site.register(UserProfile, UserProfileAdmin)
