from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone

User = get_user_model()

class FailedLoginAttempt(models.Model):
    user = models.ForeignKey(
        User, 
        on_delete=models.CASCADE, 
        null=True, 
        blank=True,
        related_name='failed_login_attempts'
    )
    ip_address = models.GenericIPAddressField()
    username_attempted = models.CharField(max_length=255)
    timestamp = models.DateTimeField(default=timezone.now)
    
    class Meta:
        db_table = 'security_failed_login_attempts'
        indexes = [
            models.Index(fields=['ip_address', 'timestamp']),
            models.Index(fields=['username_attempted', 'timestamp']),
        ]
        ordering = ['-timestamp']

class UserBlock(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='block_status'
    )
    blocked_until = models.DateTimeField()
    block_reason = models.TextField()
    permanent_block = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)
    
    class Meta:
        db_table = 'security_user_blocks'