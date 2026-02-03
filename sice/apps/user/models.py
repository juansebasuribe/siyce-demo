import os
from django.contrib.auth.models import AbstractBaseUser
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils.translation import gettext_lazy as _

from apps.user.managers import CustomUserManager
from apps.user.types import Roles

class CustomUser(AbstractBaseUser):
    
    username = models.CharField(max_length=255, unique=True)
    email = models.EmailField(max_length=255, unique=True)
    first_name = models.CharField(max_length=255)
    last_name = models.CharField(max_length=255)
    phone_number = models.CharField(max_length=10, unique=True)
    is_active = models.BooleanField(default=True, db_column='status')
    is_staff = models.BooleanField(default=False, db_column='isstaff')
    is_superuser = models.BooleanField(default=False, db_column='issuperuser')
    

    USERNAME_FIELD = 'username'
    REQUIRED_FIELDS = ['email', 'first_name', 'last_name', 'phone_number']

    objects = CustomUserManager()

    def get_full_name(self):
        return f"{self.first_name} - {self.last_name}"

    def get_short_name(self):
        return self.username

    def __str__(self):
        return self.username
    
    def has_perm(self, perm, obj=None):
        return self.is_superuser

    def has_module_perms(self, app_label):
        return self.is_superuser
  
class UserProfile(models.Model):
    """
    Modelo para extender el usuario de Django con roles personalizados
    """
    
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=20, choices=Roles.choices, default='seller')
    
    def username(self):
        return self.user.username
    
    def name(self):
        return f"{self.user.first_name} - {self.user.last_name}"
    
    def __str__(self):
        return f"{self.user.username} - {self.role}"
    
    @property
    def is_operator(self):
        return self.role == 'operator'
    
    @property
    def is_editor(self):
        return self.role == 'editor'
    
    @property
    def is_supervisor(self):
        return self.role == 'supervisor'
    
    @property
    def is_administrator(self):
        return self.role in ('administrator', 'manager')
    
    @property
    def is_seller(self):
        return self.role == 'seller'
    
    @property
    def is_seller_tt(self):
        return self.role == 'seller_tt'
    
    @property
    def is_seller_executive(self):
        return self.role == 'seller_executive'

# Señales para crear/actualizar el perfil cuando se crea/actualiza un usuario
@receiver(post_save, sender=CustomUser)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        UserProfile.objects.create(user=instance)

@receiver(post_save, sender=CustomUser)
def save_user_profile(sender, instance, **kwargs):
    try:
        instance.profile.save()
    except UserProfile.DoesNotExist:
        UserProfile.objects.create(user=instance)
