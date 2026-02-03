import React, { useMemo, useState } from 'react';
import { Menu, X, BarChart3, Package, Warehouse, Settings, Users, ShoppingCart, MapPin } from 'lucide-react';
import { useLocation, useNavigate } from 'react-router-dom';

const AdminTopNav: React.FC = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const [open, setOpen] = useState(false);

  const items = useMemo(
    () => [
      { label: 'Vista general del sistema', path: '/panel', icon: BarChart3 },
      { label: 'Productos', path: '/panel/products', icon: Package },
      { label: 'Inventario', path: '/panel/inventory', icon: Warehouse },
      { label: 'Historial de movimientos', path: '/panel/inventory-movements', icon: Package },
      { label: 'Categorías', path: '/panel/categories', icon: Settings },
      { label: 'Proveedores', path: '/panel?section=providers', icon: Users },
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

  return (
    <>
      {/* Sidebar (desktop) */}
      <aside className="hidden md:fixed md:inset-y-0 md:left-0 md:z-40 md:flex md:w-64 md:flex-col md:border-r md:border-gray-200 md:bg-white">
        <div className="flex items-center gap-2 border-b border-gray-200 px-4 py-4">
          <div className="text-sm font-semibold text-gray-700">Panel Admin</div>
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
            >
              <item.icon className="h-4 w-4" />
              {item.label}
            </button>
          ))}
        </div>
      </aside>

      {/* Mobile top bar */}
      <div className="md:hidden sticky top-0 z-40 bg-white/90 backdrop-blur border-b border-gray-200">
        <div className="w-full px-4 py-2 flex items-center justify-between">
          <div className="text-sm font-semibold text-gray-700">Panel Admin</div>
          <button
            type="button"
            onClick={() => setOpen(prev => !prev)}
            className="inline-flex items-center gap-2 rounded-lg border border-gray-300 px-3 py-2 text-sm text-gray-700"
          >
            {open ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
            Menú
          </button>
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
