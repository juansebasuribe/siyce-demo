import json
from django.http import JsonResponse
from django.utils.deprecation import MiddlewareMixin
from .services import LoginSecurityService

class LoginSecurityMiddleware(MiddlewareMixin):
    
    def process_request(self, request):
        if request.method == 'POST' and self._is_login_path(request.path):
            try:
                body = request.body.decode('utf-8')
                data = json.loads(body) if body else {}
                username = data.get('email') or data.get('username')
                
                if username:
                    ip_address = LoginSecurityService.get_client_ip(request)
                    is_blocked, reason = LoginSecurityService.is_user_blocked(username)
                    
                    if is_blocked:
                        return JsonResponse({
                            'detail': f'Cuenta temporalmente bloqueada. Razón: {reason}'
                        }, status=423)
                        
            except (json.JSONDecodeError, UnicodeDecodeError):
                pass
        
        return None
    
    def process_response(self, request, response):
        if (request.method == 'POST' and 
            self._is_login_path(request.path) and 
            response.status_code in [400, 401]):
            
            try:
                body = request.body.decode('utf-8')
                data = json.loads(body) if body else {}
                username = data.get('email') or data.get('username')
                
                if username:
                    ip_address = LoginSecurityService.get_client_ip(request)
                    LoginSecurityService.record_failed_attempt(username, ip_address)
                    
            except (json.JSONDecodeError, UnicodeDecodeError):
                pass
        
        elif (request.method == 'POST' and 
              self._is_login_path(request.path) and 
              response.status_code == 200):
            
            try:
                body = request.body.decode('utf-8')
                data = json.loads(body) if body else {}
                username = data.get('email') or data.get('username')
                
                if username:
                    LoginSecurityService.clear_failed_attempts(username)
                    
            except (json.JSONDecodeError, UnicodeDecodeError):
                pass
        
        return response
    
    def _is_login_path(self, path):
        """Verifica si la path es un endpoint de login"""
        login_paths = [
            '/auth/token/login/',
            '/auth/jwt/create/',
            '/api/auth/login/',
        ]
        return any(path.endswith(login_path) for login_path in login_paths)