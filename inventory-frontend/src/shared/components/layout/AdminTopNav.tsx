import React, { useEffect, useMemo, useState } from 'react';
import {
  Menu,
  X,
  BarChart3,
  Package,
  Warehouse,
  Settings,
  Users,
  ShoppingCart,
  MapPin,
  LogOut,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';
import { useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../../stores';

const AdminTopNav: React.FC = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const { logout, user } = useAuth();
  const [open, setOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(() => {
    if (typeof window === 'undefined') return false;
    return window.localStorage.getItem('adminSidebarCollapsed') === 'true';
  });

  useEffect(() => {
    const width = collapsed ? '4rem' : '16rem';
    document.documentElement.style.setProperty('--admin-nav-width', width);
    if (typeof window !== 'undefined') {
      window.localStorage.setItem('adminSidebarCollapsed', String(collapsed));
    }
    return () => {
      document.documentElement.style.removeProperty('--admin-nav-width');
    };
  }, [collapsed]);

  const items = useMemo(
    () => [
      { label: 'Vista general del sistema', path: '/panel', icon: BarChart3 },
      { label: 'Productos', path: '/panel/products', icon: Package },
      { label: 'Inventario', path: '/panel/inventory', icon: Warehouse },
      { label: 'Historial de movimientos', path: '/panel/inventory-movements', icon: Package },
      { label: 'Categorías', path: '/panel/categories', icon: Settings },
      { label: 'Proveedores', path: '/panel/providers', icon: Users },
      { label: 'Equipo', path: '/panel/users', icon: Users },
      { label: 'Órdenes', path: '/panel/orders', icon: ShoppingCart },
      { label: 'Ubicaciones', path: '/panel?section=locations', icon: MapPin },
      { label: 'Asignaciones', path: '/panel?section=assignments', icon: Users },
    ],
    []
  );

  const isActive = (path: string) => {
    if (path.startsWith('/panel?section=')) {
      return location.pathname === '/panel' && location.search === path.replace('/panel', '');
    }
    return location.pathname === path;
  };

  const handleNavigate = (path: string) => {
    setOpen(false);
    navigate(path);
  };

  const userLabel = useMemo(() => {
    if (!user) return 'Usuario';
    const fullName = `${user.first_name || ''} ${user.last_name || ''}`.trim();
    return fullName || user.username || user.email || 'Usuario';
  }, [user]);

  const userSubLabel = useMemo(() => {
    if (!user) return '';
    return user.email || user.username || '';
  }, [user]);

  return (
    <>
      {/* Sidebar (desktop) */}
      <aside
        className={`hidden md:fixed md:inset-y-0 md:left-0 md:z-40 md:flex md:flex-col md:border-r md:border-gray-200 md:bg-white ${
          collapsed ? 'md:w-16' : 'md:w-64'
        }`}
      >
        <div
          className={`flex items-center border-b border-gray-200 ${
            collapsed ? 'px-2 py-3 justify-center' : 'px-4 py-4 justify-between'
          }`}
        >
          {!collapsed && <div className="text-sm font-semibold text-gray-700">Panel Admin</div>}
          <button
            type="button"
            onClick={() => setCollapsed(prev => !prev)}
            className={`inline-flex items-center justify-center rounded-lg border border-gray-300 text-gray-600 hover:bg-gray-50 ${
              collapsed ? 'h-8 w-8' : 'h-7 w-7'
            }`}
            aria-label={collapsed ? 'Expandir barra lateral' : 'Contraer barra lateral'}
            title={collapsed ? 'Expandir' : 'Contraer'}
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-3 space-y-1">
          {items.map(item => (
            <button
              key={item.label}
              type="button"
              onClick={() => handleNavigate(item.path)}
              className={`flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                isActive(item.path)
                  ? 'bg-blue-600 text-white'
                  : 'text-gray-700 hover:bg-gray-100'
              }`}
              title={collapsed ? item.label : undefined}
            >
              <item.icon className="h-4 w-4" />
              {!collapsed && item.label}
            </button>
          ))}
        </div>
        <div className="border-t border-gray-200 p-3 space-y-2">
          <div
            className={`flex items-center gap-3 rounded-lg border border-gray-200 bg-gray-50 px-3 py-2 text-sm text-gray-700 ${
              collapsed ? 'justify-center' : ''
            }`}
            title={collapsed ? `${userLabel}${userSubLabel ? ` • ${userSubLabel}` : ''}` : undefined}
          >
            <Users className="h-4 w-4 text-gray-500" />
            {!collapsed && (
              <div className="min-w-0">
                <div className="truncate font-semibold">{userLabel}</div>
                {userSubLabel && <div className="truncate text-xs text-gray-500">{userSubLabel}</div>}
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={() => {
              logout();
              navigate('/auth/login', { replace: true });
            }}
            className={`flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
              collapsed ? 'justify-center' : ''
            } text-red-600 hover:bg-red-50`}
            title={collapsed ? 'Cerrar sesión' : undefined}
          >
            <LogOut className="h-4 w-4" />
            {!collapsed && 'Cerrar sesión'}
          </button>
        </div>
      </aside>

      {/* Mobile top bar */}
      <div className="md:hidden sticky top-0 z-40 bg-white/90 backdrop-blur border-b border-gray-200">
        <div className="w-full px-4 py-2 flex items-center justify-between gap-2">
          <div>
            <div className="text-sm font-semibold text-gray-700">Panel Admin</div>
            <div className="text-xs text-gray-500 truncate max-w-[160px]">{userLabel}</div>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => {
                logout();
                navigate('/auth/login', { replace: true });
              }}
              className="inline-flex items-center gap-2 rounded-lg border border-gray-300 px-3 py-2 text-sm text-gray-700"
            >
              <LogOut className="h-4 w-4" />
              Salir
            </button>
            <button
              type="button"
              onClick={() => setOpen(prev => !prev)}
              className="inline-flex items-center gap-2 rounded-lg border border-gray-300 px-3 py-2 text-sm text-gray-700"
            >
              {open ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
              Menú
            </button>
          </div>
        </div>

        {open && (
          <div className="border-t border-gray-200 bg-white">
            <div className="px-4 py-3 grid gap-2">
              {items.map(item => (
                <button
                  key={item.label}
                  type="button"
                  onClick={() => handleNavigate(item.path)}
                  className={`flex items-center gap-2 rounded-lg px-3 py-2 text-left text-sm ${
                    isActive(item.path)
                      ? 'bg-blue-50 text-blue-700'
                      : 'bg-gray-50 text-gray-700'
                  }`}
                >
                  <item.icon className="h-4 w-4" />
                  {item.label}
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </>
  );
};

export default AdminTopNav;
