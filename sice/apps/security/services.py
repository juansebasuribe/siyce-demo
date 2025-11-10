from django.utils import timezone
from datetime import timedelta
from .models import FailedLoginAttempt, UserBlock
from django.contrib.auth import get_user_model

User = get_user_model()

class LoginSecurityService:
    
    @staticmethod
    def record_failed_attempt(username, ip_address):
        """Registra un intento fallido de login"""
        try:
            user = User.objects.get(username=username)
        except User.DoesNotExist:
            user = None
        
        FailedLoginAttempt.objects.create(
            user=user,
            username_attempted=username,
            ip_address=ip_address
        )
        
        return LoginSecurityService.check_and_block_user(username, ip_address)
    
    @staticmethod
    def check_and_block_user(username, ip_address):
        """Verifica los intentos y bloquea si es necesario"""
        now = timezone.now()
        one_hour_ago = now - timedelta(hours=1)
        twenty_four_hours_ago = now - timedelta(hours=24)
        
        # Intentos en la última hora
        recent_attempts = FailedLoginAttempt.objects.filter(
            username_attempted=username,
            ip_address=ip_address,
            timestamp__gte=one_hour_ago
        ).count()
        
        # Intentos en las últimas 24 horas
        daily_attempts = FailedLoginAttempt.objects.filter(
            username_attempted=username,
            ip_address=ip_address,
            timestamp__gte=twenty_four_hours_ago
        ).count()
        
        try:
            user = User.objects.get(username=username)
        except User.DoesNotExist:
            return False
        
        # Bloquear por 1 hora después de 3 intentos fallidos
        if recent_attempts >= 3:
            block_until = now + timedelta(hours=1)
            UserBlock.objects.update_or_create(
                user=user,
                defaults={
                    'blocked_until': block_until,
                    'block_reason': f'3 intentos fallidos en 1 hora desde IP {ip_address}',
                    'permanent_block': False
                }
            )
            return True
        
        # Bloqueo permanente si hay múltiples bloqueos en 24 horas
        if daily_attempts >= 9:
            UserBlock.objects.update_or_create(
                user=user,
                defaults={
                    'blocked_until': now + timedelta(days=365),
                    'block_reason': f'Múltiples bloqueos en 24 horas desde IP {ip_address}',
                    'permanent_block': True
                }
            )
            return True
        
        return False
    
    @staticmethod
    def is_user_blocked(username):
        """Verifica si un usuario está bloqueado"""
        try:
            user = User.objects.get(username=username)
            block = UserBlock.objects.filter(user=user).first()
            
            if block:
                if timezone.now() < block.blocked_until:
                    return True, block.block_reason
                else:
                    block.delete()
                    return False, None
            return False, None
            
        except User.DoesNotExist:
            return False, None
    
    @staticmethod
    def clear_failed_attempts(username):
        """Limpia los intentos fallidos después de un login exitoso"""
        FailedLoginAttempt.objects.filter(username_attempted=username).delete()
        
        try:
            user = User.objects.get(username=username)
            UserBlock.objects.filter(user=user, permanent_block=False).delete()
        except User.DoesNotExist:
            pass
    
    @staticmethod
    def get_client_ip(request):
        """Obtiene la IP real del cliente"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip