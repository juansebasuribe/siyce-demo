from django.contrib.auth import get_user_model
from djoser.serializers import TokenCreateSerializer
from djoser.serializers import UserCreateSerializer
from rest_framework import serializers

from apps.cart.login_cart_handler import LoginCartHandler
from apps.security.services import LoginSecurityService
from apps.user.models import CustomUser
from apps.user.models import UserProfile

User = get_user_model()

class UserCreateSerializer(UserCreateSerializer):
    
    class Meta(UserCreateSerializer.Meta):
        
        model = User
        fields = (
            'id',
            'email',
            'username',
            'first_name',
            'last_name',
            'phone_number',
            'password',
        )


class CustomUserSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    role = serializers.CharField(source='profile.role', read_only=True)
    
    class Meta:
        model = CustomUser
        fields = ('id', 'username', 'name', 'email', 'first_name', 'last_name', 'phone_number', 'is_active', 'role')
    
    def validate_email(self, value):
        """
        Valida y normaliza el campo email
        """
        # Si el valor es una tupla, toma el primer elemento
        if isinstance(value, tuple):
            value = value[0]
        
        # Asegúrate de que sea un string
        if not isinstance(value, str):
            raise serializers.ValidationError("El email debe ser una cadena de texto.")
        
        # Normaliza el email (elimina espacios en blanco)
        value = value.strip()
        
        return value
    
    def get_name(self, obj):
        # Combina first_name y last_name para crear un nombre completo
        if obj.first_name and obj.last_name:
            return f"{obj.first_name} {obj.last_name}"
        elif obj.first_name:
            return obj.first_name
        elif obj.last_name:
            return obj.last_name
        else:
            return obj.username
        

class UserProfileSerializer(serializers.ModelSerializer):
    user = UserCreateSerializer(read_only=True)
    # Si quieres el username también de manera directa (aunque ya está dentro de 'user')
    username = serializers.CharField(source='user.username', read_only=True)
    
    class Meta:
        model = UserProfile
        fields = ['id', 'user', 'username', 'role']
        read_only_fields = ['id', 'username', 'role']
        
class CustomTokenCreateSerializer(TokenCreateSerializer):
    """
    Serializer para login - COMBINADO (Seguridad + Carrito)
    """
    
    def validate(self, attrs):
        # ✅ 1. VERIFICACIÓN DE SEGURIDAD (NUEVO)
        username = attrs.get('email') or attrs.get('username')
        request = self.context.get('request')
        
        if username and request:
            ip_address = LoginSecurityService.get_client_ip(request)
            
            # Verificar si el usuario está bloqueado
            is_blocked, reason = LoginSecurityService.is_user_blocked(username)
            if is_blocked:
                raise serializers.ValidationError({
                    'detail': f'Cuenta bloqueada temporalmente: {reason}'
                })
        
        try:
            # ✅ 2. LOGIN NORMAL (EXISTENTE)
            data = super().validate(attrs)
            user = self.user
            
            #print(f"🔐 Login exitoso: {user.username}")
            
            # ✅ 3. LIMPIAR INTENTOS FALLIDOS (NUEVO)
            if username:
                LoginSecurityService.clear_failed_attempts(username)
            
            # ✅ 4. CREAR CARRITO (EXISTENTE - NO TOCAR)
            if LoginCartHandler.should_create_cart(user):
                cart = LoginCartHandler.create_fresh_cart(user)
                
                # Agregar info del carrito a la respuesta
                data['cart'] = {
                    'cart_uuid': str(cart.cart_uuid),
                    'is_active': cart.is_active,
                    'total_items': cart.total_items,
                    'total_price': str(cart.total_price)
                }
                #print(f"✅ Carrito NUEVO creado: {cart.cart_uuid}")
            else:
                print(f" carrito automático")
            
            return data
            
        except serializers.ValidationError as e:
            # ✅ 5. REGISTRAR INTENTO FALLIDO (NUEVO)
            if 'Unable to log in' in str(e.detail) and username and request:
                ip_address = LoginSecurityService.get_client_ip(request)
                LoginSecurityService.record_failed_attempt(username, ip_address)
            
            # Relanzar la excepción original
            raise e
