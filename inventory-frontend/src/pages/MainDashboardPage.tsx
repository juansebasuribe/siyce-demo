import React, { useState, useCallback, useEffect, useMemo, lazy, Suspense } from 'react';
import { flushSync } from 'react-dom';
import { useLocation, useNavigate } from 'react-router-dom';
import { Portal } from '../shared/components';
import { useAuth } from '../shared/stores';
import AdminTopNav from '../shared/components/layout/AdminTopNav';
import { 
  Package, 
  Warehouse, 
  Users, 
  ShoppingCart, 
  BarChart3, 
  Settings,
  TrendingUp,
  AlertTriangle,
  Plus,
  Download,
  X,
  MapPin,
  LogOut
} from 'lucide-react';

// Importaciones estáticas (componentes ligeros)
import { ProviderList } from '../features/providers/components';
import { LocationManager, WarehouseAssignmentManager } from '../features/warehouse/components';
import { CartSidebar } from '../features/cart/components';

// Lazy loading de componentes pesados (con named exports)
const ProductCreateModal = lazy(() => 
  import('../features/products/components/ProductCreateModal').then(module => ({ default: module.ProductCreateModal }))
);
const ProductEditModal = lazy(() => 
  import('../features/products/components/ProductEditModal').then(module => ({ default: module.ProductEditModal }))
);
const CategoryCreateModal = lazy(() => 
  import('../features/categories/components/CategoryCreateModal').then(module => ({ default: module.CategoryCreateModal }))
);
const ProviderCreateModal = lazy(() => 
  import('../features/providers/components/ProviderCreateModal').then(module => ({ default: module.ProviderCreateModal }))
);
const ProviderEditModal = lazy(() => 
  import('../features/providers/components/ProviderEditModal').then(module => ({ default: module.ProviderEditModal }))
);
const UserCreateModal = lazy(() => 
  import('../features/auth/components/UserCreateModal').then(module => ({ default: module.UserCreateModal }))
);
const UserEditModal = lazy(() => 
  import('../features/auth/components/UserEditModal').then(module => ({ default: module.UserEditModal }))
);
const UserList = lazy(() => 
  import('../features/auth/components/UserList').then(module => ({ default: module.UserList }))
);

// Loading fallback
const LoadingSpinner = () => (
  <div className="flex items-center justify-center p-8">
    <div className="animate-spin w-8 h-8 border-4 border-blue-600 border-t-transparent rounded-full" />
  </div>
);

interface DashboardMetrics {
  totalProducts: number;
  totalCategories: number;
  totalProviders: number;
  lowStockItems: number;
  totalOrders: number;
  pendingOrders: number;
  deliveredOrders: number;
  revenue: number;
}

const MainDashboardPage: React.FC = () => {
  // Estados básicos
  const navigate = useNavigate();
  const location = useLocation();
  const { logout } = useAuth();
  const [activeSection, setActiveSection] = useState<string>('overview');
  const [cartOpen, setCartOpen] = useState(false);
  const [sectionModal, setSectionModal] = useState<'locations' | 'assignments' | null>(null);
  
  // Estados de modales
  const [showCreateProductModal, setShowCreateProductModal] = useState(false);
  const [showEditProductModal, setShowEditProductModal] = useState(false);
  const [productToEdit, setProductToEdit] = useState<any>(null);
  const [showCreateCategoryModal, setShowCreateCategoryModal] = useState(false);
  const [showCreateProviderModal, setShowCreateProviderModal] = useState(false);
  const [showEditProviderModal, setShowEditProviderModal] = useState(false);
  const [providerToEdit, setProviderToEdit] = useState<any>(null);
  const [showCreateUserModal, setShowCreateUserModal] = useState(false);
  const [showEditUserModal, setShowEditUserModal] = useState(false);
  const [userToEdit, setUserToEdit] = useState<any>(null);
  
  // Control de refresh
  const [refreshKey, setRefreshKey] = useState(0);

  // Métricas del dashboard
  const [dashboardMetrics, setDashboardMetrics] = useState<DashboardMetrics>({
    totalProducts: 0,
    totalCategories: 0,
    totalProviders: 0,
    lowStockItems: 0,
    totalOrders: 0,
    pendingOrders: 0,
    deliveredOrders: 0,
    revenue: 0,
  });

  // Cargar métricas solo una vez
  useEffect(() => {
    let mounted = true;
    
    const loadMetrics = async () => {
      try {
        // Importar el servicio de dashboard
        const { dashboardService } = await import('../features/dashboard/services/dashboardService');

        // Obtener todas las métricas reales del backend
        const metrics = await dashboardService.getDashboardMetrics();

        if (mounted) {
          setDashboardMetrics(metrics);
        }
      } catch (error) {
        console.error('Error loading dashboard metrics:', error);
        // En caso de error, mantener valores en 0
        if (mounted) {
          setDashboardMetrics({
            totalProducts: 0,
            totalCategories: 0,
            totalProviders: 0,
            lowStockItems: 0,
            totalOrders: 0,
            pendingOrders: 0,
            deliveredOrders: 0,
            revenue: 0,
          });
        }
      }
    };

    loadMetrics();
    
    return () => { mounted = false; };
  }, []);

  useEffect(() => {
    const params = new URLSearchParams(location.search);
    const section = params.get('section');

    if (section === 'locations' || section === 'assignments') {
      setSectionModal(section);
      setActiveSection('overview');
      return;
    }

    setSectionModal(null);
    if (section) {
      setActiveSection(section);
    }
  }, [location.search]);

  const handleCloseSectionModal = () => {
    setSectionModal(null);
    navigate('/panel');
  };

  // Handlers memoizados
  const handleCloseEditProductModal = useCallback(() => {
    setShowEditProductModal(false);
    setProductToEdit(null);
  }, []);

  const handleProductUpdated = useCallback(() => {

    // Cerrar modal de forma síncrona para que React retire el árbol del modal
    try {
      flushSync(() => {
        setShowEditProductModal(false);
        setProductToEdit(null);
      });
    } catch (e) {
      // En entornos donde flushSync no tenga efecto, caeremos al fallback
      console.warn('[MainDashboardPage] flushSync falló, usando fallback', e);
      setShowEditProductModal(false);
      setProductToEdit(null);
    }

    // Forzar desmontaje del listado y refrescar de forma ordenada
    setRefreshKey(prev => {
      const next = prev + 1;
      return next;
    });
  }, []);

  // Handlers para usuarios
  const handleEditUser = useCallback((user: any) => {
    setUserToEdit(user);
    setShowEditUserModal(true);
  }, []);

  const handleUserCreated = useCallback(() => {
    setRefreshKey(prev => prev + 1);
    setShowCreateUserModal(false);
  }, []);

  const handleUserUpdated = useCallback(() => {
    setRefreshKey(prev => prev + 1);
    setShowEditUserModal(false);
    setUserToEdit(null);
  }, []);

  // Configuración de secciones (solo metadata)
  const sectionsConfig = useMemo(() => [
    {
      id: 'overview',
      name: 'Resumen',
      icon: BarChart3,
      color: 'text-blue-600',
      bgColor: 'bg-blue-50',
      description: 'Vista general del sistema',
    },
    {
      id: 'products',
      name: 'Productos',
      icon: Package,
      color: 'text-green-600',
      bgColor: 'bg-green-50',
      description: 'Gestión completa de productos',
    },
    {
      id: 'inventory',
      name: 'Inventario',
      icon: Warehouse,
      color: 'text-purple-600',
      bgColor: 'bg-purple-50',
      description: 'Control completo de stock y ubicaciones',
    },
    {
      id: 'categories',
      name: 'Categorías',
      icon: Settings,
      color: 'text-indigo-600',
      bgColor: 'bg-indigo-50',
      description: 'Gestión de categorías de productos',
    },
    {
      id: 'providers',
      name: 'Proveedores',
      icon: Users,
      color: 'text-orange-600',
      bgColor: 'bg-orange-50',
      description: 'Gestión de proveedores',
    },
    {
      id: 'users',
      name: 'Equipo',
      icon: Users,
      color: 'text-cyan-600',
      bgColor: 'bg-cyan-50',
      description: 'Gestión de usuarios y vendedores',
    },
    {
      id: 'orders',
      name: 'Órdenes',
      icon: ShoppingCart,
      color: 'text-pink-600',
      bgColor: 'bg-pink-50',
      description: 'Gestión de órdenes',
    },
    {
      id: 'locations',
      name: 'Ubicaciones',
      icon: MapPin,
      color: 'text-indigo-600',
      bgColor: 'bg-indigo-50',
      description: 'Gestión de ubicaciones del almacén',
    },
    {
      id: 'assignments',
      name: 'Asignaciones',
      icon: Users,
      color: 'text-teal-600',
      bgColor: 'bg-teal-50',
      description: 'Asignar vendedores a bodegas',
    }
  ], []);

  // Renderizar sección activa (SOLO UNA A LA VEZ)
  const renderActiveSection = () => {
    switch (activeSection) {
      case 'overview':
        return (
          <div className="space-y-6">
            <div className="flex justify-between items-center">
              <h2 className="text-3xl font-bold text-gray-900">Panel de Control TITA</h2>
              <button className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors flex items-center space-x-2">
                <Download size={16} />
                <span>Exportar Reporte</span>
              </button>
            </div>
            
            {/* Métricas principales */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
              <div className="bg-white rounded-xl p-6 shadow-sm border border-gray-100">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-sm font-medium text-gray-600">Total Productos</p>
                    <p className="text-2xl font-bold text-gray-900">{dashboardMetrics.totalProducts.toLocaleString()}</p>
                  </div>
                  <Package className="w-8 h-8 text-blue-600" />
                </div>
                <p className="text-xs text-green-600 mt-2">↗ +12% este mes</p>
              </div>
              
              <div className="bg-white rounded-xl p-6 shadow-sm border border-gray-100">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-sm font-medium text-gray-600">Stock Bajo</p>
                    <p className="text-2xl font-bold text-orange-600">{dashboardMetrics.lowStockItems}</p>
                  </div>
                  <AlertTriangle className="w-8 h-8 text-orange-600" />
                </div>
                <p className="text-xs text-orange-600 mt-2">Requiere atención</p>
              </div>
              
              <button
                onClick={() => navigate('/panel/orders')}
                className="bg-white rounded-xl p-6 shadow-sm border border-gray-100 hover:shadow-md hover:border-green-200 transition-all text-left cursor-pointer"
              >
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-sm font-medium text-gray-600">Órdenes Pendientes</p>
                    <p className="text-2xl font-bold text-green-600">{dashboardMetrics.pendingOrders}</p>
                  </div>
                  <ShoppingCart className="w-8 h-8 text-green-600" />
                </div>
                <p className="text-xs text-gray-500 mt-2">{dashboardMetrics.totalOrders} total</p>
                <p className="text-xs text-green-600 mt-1 font-medium">→ Click para gestionar</p>
              </button>
              
              <div className="bg-white rounded-xl p-6 shadow-sm border border-gray-100">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-sm font-medium text-gray-600">Ingresos</p>
                    <p className="text-2xl font-bold text-purple-600">${dashboardMetrics.revenue.toLocaleString()}</p>
                  </div>
                  <TrendingUp className="w-8 h-8 text-purple-600" />
                </div>
                <p className="text-xs text-purple-600 mt-2">↗ +8% este mes</p>
              </div>
            </div>
            
            {/* Estadísticas adicionales */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              <div className="bg-gradient-to-br from-blue-50 to-blue-100 rounded-xl p-6 border border-blue-200">
                <div className="flex items-center justify-between mb-3">
                  <h4 className="text-sm font-semibold text-blue-900">Estado del Inventario</h4>
                  <Package className="w-5 h-5 text-blue-600" />
                </div>
                <div className="space-y-2">
                  <div className="flex justify-between text-sm">
                    <span className="text-blue-700">Total productos:</span>
                    <span className="font-bold text-blue-900">{dashboardMetrics.totalProducts}</span>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span className="text-blue-700">Con stock bajo:</span>
                    <span className="font-bold text-orange-600">{dashboardMetrics.lowStockItems}</span>
                  </div>
                  <div className="w-full bg-blue-200 rounded-full h-2 mt-3">
                    <div 
                      className="bg-blue-600 h-2 rounded-full transition-all duration-300"
                      style={{ 
                        width: dashboardMetrics.totalProducts > 0 
                          ? `${Math.max(5, 100 - (dashboardMetrics.lowStockItems / dashboardMetrics.totalProducts * 100))}%` 
                          : '100%' 
                      }}
                    />
                  </div>
                  <p className="text-xs text-blue-600 text-right mt-1">
                    {dashboardMetrics.totalProducts > 0 
                      ? `${((1 - dashboardMetrics.lowStockItems / dashboardMetrics.totalProducts) * 100).toFixed(1)}% saludable`
                      : 'Sin datos'}
                  </p>
                </div>
              </div>

              <div className="bg-gradient-to-br from-green-50 to-green-100 rounded-xl p-6 border border-green-200">
                <div className="flex items-center justify-between mb-3">
                  <h4 className="text-sm font-semibold text-green-900">Estado de Órdenes</h4>
                  <ShoppingCart className="w-5 h-5 text-green-600" />
                </div>
                <div className="space-y-2">
                  <div className="flex justify-between text-sm">
                    <span className="text-green-700">Total órdenes:</span>
                    <span className="font-bold text-green-900">{dashboardMetrics.totalOrders}</span>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span className="text-green-700">Pendientes:</span>
                    <span className="font-bold text-amber-600">{dashboardMetrics.pendingOrders}</span>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span className="text-green-700">Entregadas:</span>
                    <span className="font-bold text-green-600">{dashboardMetrics.deliveredOrders}</span>
                  </div>
                  <div className="w-full bg-green-200 rounded-full h-2 mt-3">
                    <div 
                      className="bg-green-600 h-2 rounded-full transition-all duration-300"
                      style={{ 
                        width: dashboardMetrics.totalOrders > 0 
                          ? `${(dashboardMetrics.deliveredOrders / dashboardMetrics.totalOrders * 100)}%` 
                          : '0%' 
                      }}
                    />
                  </div>
                  <p className="text-xs text-green-600 text-right mt-1">
                    {dashboardMetrics.totalOrders > 0 
                      ? `${((dashboardMetrics.deliveredOrders / dashboardMetrics.totalOrders) * 100).toFixed(1)}% completadas`
                      : 'Sin órdenes'}
                  </p>
                </div>
              </div>

              <div className="bg-gradient-to-br from-purple-50 to-purple-100 rounded-xl p-6 border border-purple-200">
                <div className="flex items-center justify-between mb-3">
                  <h4 className="text-sm font-semibold text-purple-900">Catálogo</h4>
                  <BarChart3 className="w-5 h-5 text-purple-600" />
                </div>
                <div className="space-y-2">
                  <div className="flex justify-between text-sm">
                    <span className="text-purple-700">Categorías:</span>
                    <span className="font-bold text-purple-900">{dashboardMetrics.totalCategories}</span>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span className="text-purple-700">Proveedores:</span>
                    <span className="font-bold text-purple-900">{dashboardMetrics.totalProviders}</span>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span className="text-purple-700">Productos:</span>
                    <span className="font-bold text-purple-900">{dashboardMetrics.totalProducts}</span>
                  </div>
                  <div className="mt-3 p-2 bg-purple-200 rounded-lg">
                    <p className="text-xs text-purple-800 text-center font-medium">
                      {dashboardMetrics.totalCategories > 0 
                        ? `${(dashboardMetrics.totalProducts / dashboardMetrics.totalCategories).toFixed(1)} productos/categoría`
                        : 'Crea categorías primero'}
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        );

      case 'providers':
        return (
          <div className="space-y-6">
            <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center space-y-4 sm:space-y-0">
              <div>
                <h2 className="text-3xl font-bold text-gray-900">Gestión de Proveedores</h2>
                <p className="text-gray-600 mt-1">Control de proveedores y calificaciones</p>
              </div>
              <button 
                onClick={() => setShowCreateProviderModal(true)}
                className="px-4 py-2 bg-orange-600 text-white rounded-lg hover:bg-orange-700 transition-colors flex items-center space-x-2"
              >
                <Plus size={16} />
                <span>Nuevo Proveedor</span>
              </button>
            </div>
            
            <div className="bg-white rounded-xl shadow-sm border border-gray-100">
              <div className="p-6 border-b border-gray-100">
                <h3 className="text-lg font-semibold">Lista de Proveedores</h3>
              </div>
              <div className="p-6">
                <ProviderList
                  onProviderEdit={(provider) => {
                    setProviderToEdit(provider);
                    setShowEditProviderModal(true);
                  }}
                  onProviderSelect={(provider) => {
                    setProviderToEdit(provider);
                    setShowEditProviderModal(true);
                  }}
                />
              </div>
            </div>
          </div>
        );

      case 'users':
        return (
          <div className="space-y-6">
            <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center space-y-4 sm:space-y-0">
              <div>
                <h2 className="text-3xl font-bold text-gray-900">Gestión de Equipo</h2>
                <p className="text-gray-600 mt-1">Control de usuarios y vendedores</p>
              </div>
              <div className="flex flex-wrap gap-3">
                <button 
                  onClick={() => setShowCreateUserModal(true)}
                  className="px-4 py-2 bg-cyan-600 text-white rounded-lg hover:bg-cyan-700 transition-colors flex items-center space-x-2"
                >
                  <Plus size={16} />
                  <span>Nuevo Usuario</span>
                </button>
              </div>
            </div>
            
            <div className="bg-white rounded-xl shadow-sm border border-gray-100">
              <div className="p-6 border-b border-gray-100">
                <h3 className="text-lg font-semibold">Lista de Usuarios</h3>
              </div>
              <div className="p-6">
                <Suspense fallback={<LoadingSpinner />}>
                  <UserList
                    refreshKey={refreshKey}
                    onUserEdit={handleEditUser}
                  />
                </Suspense>
              </div>
            </div>
          </div>
        );

      case 'locations':
        return <LocationManager />;

      case 'assignments':
        return <WarehouseAssignmentManager />;

      default:
        return null;
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-50 to-gray-100 md:pl-64">
      <AdminTopNav />
      {/* Header */}
      <header className="bg-white/80 backdrop-blur-sm shadow-sm border-b border-gray-200/50 sticky top-0 z-40">
        <div className="w-full max-w-screen-2xl mx-auto px-4 sm:px-6 lg:px-10">
          <div className="flex justify-between items-center h-16">
            <div className="flex items-center space-x-4">
              <div className="w-8 h-8 bg-gradient-to-r from-blue-600 to-purple-600 rounded-lg flex items-center justify-center">
                <Package className="w-5 h-5 text-white" />
              </div>
              <div>
                <h1 className="text-xl font-bold text-gray-900">
                  Panel Administrativo TITA
                </h1>
                <p className="text-xs text-gray-500">Sistema de Inventario Comercializadora</p>
              </div>
            </div>
            <div className="flex items-center space-x-4">
              <button
                onClick={() => setCartOpen(true)}
                className="relative p-2 text-gray-600 hover:text-gray-900 transition-colors hover:bg-gray-100 rounded-lg"
              >
                <ShoppingCart className="w-5 h-5" />
                <span className="absolute -top-1 -right-1 bg-red-500 text-white text-xs rounded-full h-4 w-4 flex items-center justify-center">
                  0
                </span>
              </button>
              <button
                onClick={() => {
                  logout();
                  navigate('/auth/login', { replace: true });
                }}
                className="flex items-center space-x-2 px-3 py-2 text-sm font-medium text-gray-600 hover:text-gray-900 hover:bg-gray-100 rounded-lg transition-colors"
              >
                <LogOut className="w-4 h-4" />
                <span>Cerrar sesión</span>
              </button>
              <div className="flex items-center space-x-2">
                <div className="w-8 h-8 bg-gradient-to-r from-orange-400 to-pink-400 rounded-full flex items-center justify-center">
                  <span className="text-xs font-medium text-white">AD</span>
                </div>
                <div className="text-sm">
                  <p className="font-medium text-gray-900">Administrador</p>
                  <p className="text-xs text-gray-500">admin@tita.com</p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </header>

      <div className="w-full max-w-screen-2xl mx-auto px-4 sm:px-6 lg:px-10 py-8">
        <div className="flex flex-col">
          <main className="w-full space-y-8">
            <div className="bg-white/60 backdrop-blur-sm rounded-xl border border-gray-200/50 overflow-x-hidden overflow-y-auto">
              {renderActiveSection()}
            </div>
          </main>
        </div>
      </div>

      {sectionModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-5xl max-h-[90vh] overflow-hidden rounded-2xl bg-white shadow-2xl">
            <div className="flex items-center justify-between border-b border-gray-200 px-6 py-4">
              <div>
                <h2 className="text-lg font-semibold text-gray-900">
                  {sectionModal === 'locations' ? 'Ubicaciones' : 'Asignaciones'}
                </h2>
                <p className="text-sm text-gray-500">
                  {sectionModal === 'locations'
                    ? 'Gestión de ubicaciones del almacén'
                    : 'Asignar vendedores a bodegas'}
                </p>
              </div>
              <button
                type="button"
                onClick={handleCloseSectionModal}
                className="rounded-lg p-2 text-gray-400 transition-colors hover:bg-gray-100 hover:text-gray-600"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="max-h-[calc(90vh-80px)] overflow-y-auto p-6">
              {sectionModal === 'locations' ? <LocationManager /> : <WarehouseAssignmentManager />}
            </div>
          </div>
        </div>
      )}

      {/* Cart Sidebar */}
      <CartSidebar
        isOpen={cartOpen}
        onClose={() => setCartOpen(false)}
        onCheckout={() => {
          setCartOpen(false);
        }}
        
      />

      {/* Modales con Lazy Loading */}
      {showCreateProductModal && (
        <Suspense fallback={null}>
          <ProductCreateModal
            isOpen={showCreateProductModal}
            onClose={() => setShowCreateProductModal(false)}
            onProductCreated={(product: any) => {
              setShowCreateProductModal(false);
              setRefreshKey(prev => prev + 1);
            }}
          />
        </Suspense>
      )}

      {showCreateCategoryModal && (
        <Suspense fallback={null}>
          <CategoryCreateModal
            isOpen={showCreateCategoryModal}
            onClose={() => setShowCreateCategoryModal(false)}
            onCategoryCreated={(category: any) => {
              setShowCreateCategoryModal(false);
              // Usar setTimeout para evitar conflictos con el cierre del modal
              setTimeout(() => {
                setRefreshKey(prev => prev + 1);
              }, 100);
            }}
          />
        </Suspense>
      )}

      {showCreateProviderModal && (
        <Suspense fallback={null}>
          <ProviderCreateModal
            isOpen={showCreateProviderModal}
            onClose={() => setShowCreateProviderModal(false)}
            onProviderCreated={(provider: any) => {
              setShowCreateProviderModal(false);
              // Usar setTimeout para evitar conflictos con el cierre del modal
              setTimeout(() => {
                setRefreshKey(prev => prev + 1);
              }, 100);
            }}
          />
        </Suspense>
      )}

      {showEditProviderModal && (
        <Suspense fallback={null}>
          <ProviderEditModal
            isOpen={showEditProviderModal}
            onClose={() => {
              setShowEditProviderModal(false);
              setProviderToEdit(null);
            }}
            provider={providerToEdit}
            onProviderUpdated={(provider: any) => {
              setShowEditProviderModal(false);
              setProviderToEdit(null);
              setRefreshKey(prev => prev + 1);
            }}
          />
        </Suspense>
      )}

      {showCreateUserModal && (
        <Suspense fallback={null}>
          <UserCreateModal
            isOpen={showCreateUserModal}
            onClose={() => setShowCreateUserModal(false)}
            onSuccess={handleUserCreated}
          />
        </Suspense>
      )}

      {showEditUserModal && (
        <Suspense fallback={null}>
          <UserEditModal
            isOpen={showEditUserModal}
            onClose={() => {
              setShowEditUserModal(false);
              setUserToEdit(null);
            }}
            user={userToEdit}
            onSuccess={handleUserUpdated}
          />
        </Suspense>
      )}

      {showEditProductModal && (
        <Suspense fallback={null}>
          <Portal>
            <ProductEditModal
              isOpen={showEditProductModal}
              onClose={handleCloseEditProductModal}
              product={productToEdit}
              onProductUpdated={handleProductUpdated}
            />
          </Portal>
        </Suspense>
      )}
    </div>
  );
};

export default MainDashboardPage;


