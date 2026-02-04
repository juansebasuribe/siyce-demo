from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError

from apps.cart.services import CartService
from apps.user.models import CustomUser
from apps.user.models import UserProfile
from apps.user.serializers import CustomUserSerializer
from apps.user.serializers import UserProfileSerializer
from apps.user.permissions import IsSupervisor
from apps.user.permissions import IsSupervisorOrAdmin
from apps.user.permissions import PermissionsByRole
from apps.user.types import Roles


@api_view(['POST'])
def custom_login_view(request):
    """
    Vista de login personalizada que incluye creación de carrito
    """
    # Tu lógica de autenticación aquí...
    
    # Después de autenticar exitosamente:
    user = request.user  # o el usuario autenticado
    
    # Asegurar carrito activo
    cart_service = CartService()
    cart = cart_service.ensure_user_has_active_cart(user)
    
    # Incluir información del carrito en la respuesta
    response_data = {
        'token': 'tu_token',
        'user': {
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'role': user.role
        },
        'cart': {
            'cart_uuid': str(cart.cart_uuid),
            'is_active': cart.is_active,
            'total_items': cart.total_items,
            'total_price': str(cart.total_price)
        }
    }
    
    return Response(response_data, status=status.HTTP_200_OK)


class UserListAPIView(APIView):
    """
    APIView para listar y crear usuarios.
    Solo accesible para supervisores y administradores.
    """
    permission_classes = [IsAuthenticated, IsSupervisor]
    
    def get(self, request):
        users = CustomUser.objects.all()
        serializer = CustomUserSerializer(users, many=True)
        return Response(serializer.data)
    
    def post(self, request):
        serializer = UserProfileSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class UserDetailAPIView(APIView):
    """
    APIView para recuperar, actualizar o eliminar un usuario.
    Solo accesible para supervisores y administradores.
    """
    permission_classes = [IsAuthenticated, IsSupervisor]
    
    def get_object(self, pk):
        try:
            return CustomUser.objects.get(pk=pk)
        except CustomUser.DoesNotExist:
            return None
    
    def get(self, request, pk):
        user = self.get_object(pk)
        if user is None:
            return Response(
                {'error': 'Usuario no encontrado'}, 
                status=status.HTTP_404_NOT_FOUND
            )
        serializer = CustomUserSerializer(user)
        return Response(serializer.data)
    
    def put(self, request, pk):
        user = self.get_object(pk)
        if user is None:
            return Response(
                {'error': 'Usuario no encontrado'}, 
                status=status.HTTP_404_NOT_FOUND
            )
        serializer = CustomUserSerializer(user, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def patch(self, request, pk):
        user = self.get_object(pk)
        if user is None:
            return Response(
                {'error': 'Usuario no encontrado'}, 
                status=status.HTTP_404_NOT_FOUND
            )
        serializer = CustomUserSerializer(user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def delete(self, request, pk):
        user = self.get_object(pk)
        if user is None:
            return Response(
                {'error': 'Usuario no encontrado'}, 
                status=status.HTTP_404_NOT_FOUND
            )
        # Soft delete: desactivar usuario para evitar conflictos con relaciones protegidas
        user.is_active = False
        user.save(update_fields=['is_active'])
        return Response(status=status.HTTP_204_NO_CONTENT)


class UserProfileListAPIView(APIView):
    """
    APIView para listar y crear perfiles de usuario.
    """
    permission_classes = [IsAuthenticated, IsSupervisor]
    
    def get_object(self, pk):
        try:
            return CustomUser.objects.get(pk=pk)
        except CustomUser.DoesNotExist:
            return None
    
    def get(self, request):
        profiles = UserProfile.objects.all()
        serializer = UserProfileSerializer(profiles, many=True)
        return Response(serializer.data)
    
    def post(self, request, pk):
        user = self.get_object(pk)
        # Verificar permisos específicos para creación
        #if not (request.user.profile.is_supervisor or request.user.profile.is_administrator):
        if not (user.profile.is_supervisor or user.profile.is_administrator):
            return Response(
                {'error': 'No tiene permisos para crear perfiles'}, 
                status=status.HTTP_403_FORBIDDEN
            )
        
        serializer = UserProfileSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class UserProfileDetailAPIView(APIView):
    """
    APIView para recuperar, actualizar o eliminar un perfil de usuario.
    """
    permission_classes = [IsSupervisorOrAdmin]
    
    def get_object_user(self, pk):
        try:
            return CustomUser.objects.get(pk=pk)
        except CustomUser.DoesNotExist:
            return None
    
    def get_object_profile(self, pk):
        try:
            return UserProfile.objects.get(pk=pk)
        except UserProfile.DoesNotExist:
            return None
    
    def get(self, request, pk):
        profile = self.get_object_profile(pk)
        if profile is None:
            return Response(
                {'error': 'Perfil no encontrado'}, 
                status=status.HTTP_404_NOT_FOUND
            )
        serializer = UserProfileSerializer(profile)
        return Response(serializer.data)
    
    def put(self, request, pk):
        profile = self.get_object(pk)
        user = self.get_object_user(pk)
        if profile is None:
            return Response(
                {'error': 'Perfil no encontrado'}, 
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Verificar permisos específicos para modificación
        if not (user.profile.is_supervisor or user.profile.is_administrator):
            return Response(
                {'error': 'No tiene permisos para modificar perfiles'}, 
                status=status.HTTP_403_FORBIDDEN
            )
        
        serializer = UserProfileSerializer(profile, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def patch(self, request, pk):
        profile = self.get_object_profile(pk)
        user = self.get_object_user(pk)
        if profile is None:
            return Response(
                {'error': 'Perfil no encontrado'}, 
                status=status.HTTP_404_NOT_FOUND
            )
        #print("WWWWWWWWWWWWWWWWWWWWWWWWWW", user.profile)
        # Verificar permisos específicos para modificación
        if not (user.profile.is_supervisor or user.profile.is_administrator):
            return Response(
                {'error': 'No tiene permisos para modificar perfiles'}, 
                status=status.HTTP_403_FORBIDDEN
            )
        
        serializer = UserProfileSerializer(profile, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def delete(self, request, pk):
        profile = self.get_object_profile(pk)
        user = self.get_object_user(pk)
        if profile is None:
            return Response(
                {'error': 'Perfil no encontrado'}, 
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Verificar permisos específicos para eliminación
        if not (user.profile.is_supervisor or user.profile.is_administrator):
            return Response(
                {'error': 'No tiene permisos para eliminar perfiles'}, 
                status=status.HTTP_403_FORBIDDEN
            )
        
        profile.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MyProfileAPIView(APIView):
    """
    APIView para que un usuario obtenga su propio perfil.
    """
    permission_classes = [IsAuthenticated]
    
    def get_object_user(self, pk):
        try:
            return CustomUser.objects.get(pk=pk)
        except CustomUser.DoesNotExist:
            return None
    
    def get(self, request, pk):
        user = self.get_object_user(pk)
        try:
            profile = UserProfile.objects.get(user=user)
            serializer = UserProfileSerializer(profile)
            return Response(serializer.data)
        except UserProfile.DoesNotExist:
            return Response(
                {'error': 'Perfil no encontrado'}, 
                status=status.HTTP_404_NOT_FOUND
            )


class ChangeRoleAPIView(APIView):
    """
    APIView para cambiar el rol de un usuario.
    Solo accesible para supervisores y administradores.
    """
    permission_classes = [IsSupervisorOrAdmin]
    
    def post(self, request, pk):
        try:
            profile = UserProfile.objects.get(pk=pk)
        except UserProfile.DoesNotExist:
            return Response(
                {'error': 'Perfil no encontrado'}, 
                status=status.HTTP_404_NOT_FOUND
            )
        
        new_role = request.data.get('role')
        
        if new_role not in Roles:
            return Response(
                {'error': 'Rol no válido'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        profile.role = new_role
        profile.save()
        
        serializer = UserProfileSerializer(profile)
        return Response(serializer.data)


class JWTLogoutView(APIView):
    """
    Invalida el refresh token (logout seguro).
    """
    permission_classes = [AllowAny]

    def post(self, request):
        refresh = request.data.get('refresh')
        if not refresh:
            return Response({'detail': 'Refresh token requerido'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            token = RefreshToken(refresh)
            token.blacklist()
            return Response(status=status.HTTP_205_RESET_CONTENT)
        except TokenError:
            return Response({'detail': 'Token inválido'}, status=status.HTTP_400_BAD_REQUEST)
    
    
