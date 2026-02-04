// src/shared/services/userService.ts

/**
 * Servicio para gestión de usuarios y vendedores
 */

import { apiClient } from './index';
import type { User, UserProfile, UserRole } from '../types/entities';

export interface UserCreate {
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  phone_number: string;
  password: string;
  role?: UserRole;
}

class UserService {
  private static instance: UserService;
  private readonly baseUrl = '/api/user/v1/users/';

  static getInstance(): UserService {
    if (!UserService.instance) {
      UserService.instance = new UserService();
    }
    return UserService.instance;
  }

  /** clase activacion de cuenta */
  async activateAccount(payload: { uid: string; token: string }): Promise<void> {
    await apiClient.post('/auth/users/activation/', payload);
  }

  /** reenviar correo de activacion */
  async resendActivation(email: string): Promise<void> {
    await apiClient.post('/auth/users/resend_activation/', { email });
  }

  /**
   * Obtener lista de usuarios
   */
  async getUsers(): Promise<User[]> {
    try {
      const response = await apiClient.get<User[]>(this.baseUrl);
      return response;
    } catch (error: any) {
      // Fallback a Djoser
      try {
        const response = await apiClient.get<any[]>('/auth/users/');
        // Normalizar al tipo User mínimo que usa la UI
        return (response || []).map((u: any) => ({
          id: u.id,
          username: u.username,
          email: u.email,
          first_name: u.first_name || '',
          last_name: u.last_name || '',
          phone_number: u.phone_number || '',
          is_active: typeof u.is_active === 'boolean' ? u.is_active : true,
          is_staff: !!u.is_staff,
          is_superuser: !!u.is_superuser,
          // profile puede no venir; se cargan perfiles aparte donde se necesite
        })) as unknown as User[];
      } catch (fallbackErr: any) {
        throw new Error(fallbackErr.response?.data?.message || 'Error al obtener usuarios');
      }
    }
  }

  /**
   * Obtener usuario por ID
   */
  async getUserById(id: number): Promise<User> {
    try {
      const response = await apiClient.get<User>(`${this.baseUrl}${id}/`);
      return response;
    } catch (error: any) {
      // Fallback a Djoser
      try {
        const u = await apiClient.get<any>(`/auth/users/${id}/`);
        const user: any = {
          id: u.id,
          username: u.username,
          email: u.email,
          first_name: u.first_name || '',
          last_name: u.last_name || '',
          phone_number: u.phone_number || '',
          is_active: typeof u.is_active === 'boolean' ? u.is_active : true,
          is_staff: !!u.is_staff,
          is_superuser: !!u.is_superuser,
        };
        return user as User;
      } catch (fallbackErr: any) {
        throw new Error(fallbackErr.response?.data?.message || 'Error al obtener usuario');
      }
    }
  }

  /**
   * Crear nuevo usuario
   */
  async createUser(userData: UserCreate): Promise<User> {
    try {
      // Usar Djoser para crear usuarios (requiere re_password)
      const payload: any = {
        username: userData.username,
        email: userData.email,
        first_name: userData.first_name,
        last_name: userData.last_name,
        phone_number: userData.phone_number,
        password: userData.password,
        re_password: userData.password,
      };

      const created = await apiClient.post<User>('/auth/users/', payload);

      // Intentar enviar correo de activacion si aplica (best-effort)
      if (userData.email) {
        try {
          await apiClient.post('/auth/users/resend_activation/', { email: userData.email });
        } catch (activationErr) {
          console.warn('No se pudo enviar el correo de activacion:', activationErr);
        }
      }


      // Si se pasó un rol, intentar asignarlo vía profiles
      if (userData.role && (created as any)?.id) {
        try {
          const profile = await apiClient.get<UserProfile>(`/api/user/v1/my-profile/${(created as any).id}/`);
          if (profile?.id) {
            await this.changeUserRole(profile.id, userData.role);
          }
        } catch (roleErr) {
          console.warn('No se pudo asignar el rol al usuario creado:', roleErr);
        }
      }

      return created;
    } catch (error: any) {
      console.error('❌ Error creating user:', error.response || error);
      const data = error.response?.data;
      const details = error?.details;
      // Mensajes comunes de Djoser
      const source = details || data;
      if (source?.password?.length) throw new Error(source.password[0]);
      if (source?.re_password?.length) throw new Error(source.re_password[0]);
      if (source?.email?.length) throw new Error(source.email[0]);
      if (source?.username?.length) throw new Error(source.username[0]);
      if (source?.phone_number?.length) throw new Error(source.phone_number[0]);
      if (source?.detail) throw new Error(source.detail);
      if (source?.non_field_errors?.length) throw new Error(source.non_field_errors[0]);
      if (source && typeof source === 'object') {
        const firstKey = Object.keys(source)[0];
        if (firstKey && Array.isArray(source[firstKey]) && source[firstKey][0]) {
          throw new Error(source[firstKey][0]);
        }
      }
      throw new Error(source?.message || 'Error al crear usuario');
    }
  }

  /**
   * Actualizar usuario
   */
  async updateUser(id: number, userData: Partial<UserCreate>): Promise<User> {
    try {
      const response = await apiClient.patch<User>(`${this.baseUrl}${id}/`, userData);
      return response;
    } catch (error: any) {
      // Fallback a Djoser
      try {
        const response = await apiClient.patch<User>(`/auth/users/${id}/`, userData);
        return response;
      } catch (fallbackErr: any) {
        throw new Error(fallbackErr.response?.data?.message || 'Error al actualizar usuario');
      }
    }
  }

  /**
   * Eliminar usuario
   */
  async deleteUser(id: number): Promise<void> {
    try {
      await apiClient.delete(`${this.baseUrl}${id}/`);
    } catch (error: any) {
      // Fallback a Djoser
      try {
        await apiClient.delete(`/auth/users/${id}/`);
      } catch (fallbackErr: any) {
        throw new Error(fallbackErr.response?.data?.message || 'Error al eliminar usuario');
      }
    }
  }

  /**
   * Activar/desactivar usuario
   */
  async toggleUserStatus(id: number, currentStatus?: boolean): Promise<User> {
    try {
      const desired = typeof currentStatus === 'boolean' ? !currentStatus : undefined;
      const payload: any = {};
      if (typeof desired === 'boolean') payload.is_active = desired;
      if (Object.keys(payload).length === 0) {
        const user = await this.getUserById(id);
        payload.is_active = !user.is_active;
      }
      const response = await apiClient.patch<User>(`${this.baseUrl}${id}/`, payload);
      return response;
    } catch (error: any) {
      // Fallback a Djoser
      try {
        const response = await apiClient.patch<User>(`/auth/users/${id}/`, {
          is_active: typeof currentStatus === 'boolean' ? !currentStatus : true,
        });
        return response;
      } catch (fallbackErr: any) {
        throw new Error(fallbackErr.response?.data?.message || 'Error al cambiar estado del usuario');
      }
    }
  }

  /**
   * Cambiar rol de usuario
   */
  async changeUserRole(profileId: number, role: UserRole): Promise<UserProfile> {
    try {
      const response = await apiClient.post<UserProfile>(
        `/api/user/v1/profiles/${profileId}/change-role/`, 
        { role }
      );
      return response;
    } catch (error: any) {
      throw new Error(error.response?.data?.message || 'Error al cambiar rol del usuario');
    }
  }

  /**
   * Buscar perfil por userId
   */
  async getProfileByUserId(userId: number): Promise<UserProfile | null> {
    try {
      // Backend expone un endpoint dedicado para obtener perfil por user id
      return await apiClient.get<UserProfile>(`/api/user/v1/my-profile/${userId}/`);
    } catch {
      try {
        const resp = await apiClient.get<any>(`/api/user/v1/profiles/`);
        const arr = Array.isArray(resp) ? resp : (resp?.results || []);
        const match = arr.find((p: any) => p?.user === userId);
        return match ? (match as UserProfile) : null;
      } catch {
        return null;
      }
    }
  }

  /**
   * Cambiar rol por userId cuando no se conoce profileId
   */
  async changeUserRoleByUserId(userId: number, role: UserRole): Promise<UserProfile | null> {
    const prof = await this.getProfileByUserId(userId);
    if (prof?.id) {
      return this.changeUserRole(prof.id, role);
    }
    return null;
  }

  /**
   * Solicita el envío de correo para restablecer contraseña
   */
  async requestPasswordReset(email: string): Promise<void> {
    await apiClient.post('/auth/users/reset_password/', { email });
  }

  /**
   * Confirma el restablecimiento de contraseña usando el token enviado por email
   */
  async confirmResetPassword(payload: { uid: string; token: string; new_password: string }): Promise<void> {
    await apiClient.post('/auth/users/reset_password_confirm/', {
      uid: payload.uid,
      token: payload.token,
      new_password: payload.new_password,
      re_new_password: payload.new_password,
    });
  }

  
}

// Exportar instancia singleton
export const userService = UserService.getInstance();
export default userService;
