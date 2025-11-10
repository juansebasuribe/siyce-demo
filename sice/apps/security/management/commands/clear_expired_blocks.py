from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.security.models import UserBlock, FailedLoginAttempt
from datetime import timedelta

class Command(BaseCommand):
    help = 'Limpia bloques expirados e intentos fallidos antiguos'
    
    def handle(self, *args, **options):
        now = timezone.now()
        
        # Eliminar bloques expirados
        expired_blocks = UserBlock.objects.filter(
            blocked_until__lt=now,
            permanent_block=False
        )
        count_blocks = expired_blocks.count()
        expired_blocks.delete()
        
        # Eliminar intentos fallidos antiguos (más de 30 días)
        old_attempts = FailedLoginAttempt.objects.filter(
            timestamp__lt=now - timedelta(days=30)
        )
        count_attempts = old_attempts.count()
        old_attempts.delete()
        
        self.stdout.write(
            self.style.SUCCESS(
                f'✅ Eliminados {count_blocks} bloques expirados y {count_attempts} intentos antiguos'
            )
        )