// src/pages/SellerDashboardPage.tsx
import React, { useState, useEffect, useMemo, lazy, Suspense } from 'react';
import { useNavigate } from 'react-router-dom';
import { 
  AlertCircle,
} from 'lucide-react';
import { useAuth } from '../shared/stores';
import warehouseService, { type WarehouseAssignment } from '../shared/services/warehouseService';
import { cartService } from '../features/products/services/cartService';
import { categoryService } from '../features/products/services/categoryService';
import type { Product, ProductSimple } from '../shared/types/product.types';
import ProductDetailsModal from '../features/products/components/ProductDetailsModal';
import { DraggableCartButton } from '../features/cart/components/DraggableCartButton';
import SellerHeader, { type StockFilter } from '../shared/components/SellerHeader';
import type { SellerHeaderMenuItem } from '../shared/components/SellerHeader';

// Lazy load components
const OrderHistory = lazy(() => import('../features/order/components/OrderHistory'));
const ProductList = lazy(() => import('../features/products/components/ProductList'));

// ========================
// SELLER DASHBOARD PAGE
// ========================
const SellerDashboardPage: React.FC = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const canBypassWarehouse = !!(
    user?.is_superuser ||
    user?.is_staff ||
    ['manager', 'supervisor', 'editor'].includes(user?.profile?.role || '')
  );
  
  // State
  const [activeSection, setActiveSection] = useState<string>('products');
  const [warehouseAssignments, setWarehouseAssignments] = useState<WarehouseAssignment[]>([]);
  const [loading, setLoading] = useState(true);
  const [cartItemCount, setCartItemCount] = useState(0);
  const [selectedProduct, setSelectedProduct] = useState<Product | null>(null);
  const [isDetailsOpen, setIsDetailsOpen] = useState(false);
  const [headerSearch, setHeaderSearch] = useState('');
  const [headerCategory, setHeaderCategory] = useState<number | ''>('');
  const [headerStock, setHeaderStock] = useState<StockFilter>('all');
  const [headerFilterToken, setHeaderFilterToken] = useState(0);
  const [categories, setCategories] = useState<{ id: number; name: string }[]>([]);
  const filterOverrides = useMemo(
    () => ({
      search: headerSearch || undefined,
      category: headerCategory ? String(headerCategory) : undefined,
      ...(headerStock === 'low'
        ? { needs_restock: true }
        : headerStock === 'out'
        ? { in_stock: false }
        : {})
    }),
    [headerSearch, headerCategory, headerStock]
  );
  // ========================
  // EFFECTS
  // ========================
  useEffect(() => {
    loadWarehouseAssignments();
    loadCartCount();
  }, []);

  useEffect(() => {
    let canceled = false;

    (async () => {
      try {
        const categoryResponse = await categoryService.getCategories();
        if (!canceled) {
          setCategories(categoryResponse.results.map(({ id, name }) => ({ id, name })));
        }
      } catch (error) {
        console.error('Error al cargar categorías:', error);
      }
    })();

    return () => {
      canceled = true;
    };
  }, []);

  // Recargar contador cuando vuelve a la página
  useEffect(() => {
    const handleFocus = () => {
      loadCartCount();
    };
    window.addEventListener('focus', handleFocus);
    return () => window.removeEventListener('focus', handleFocus);
  }, []);

  // ========================
  // HANDLERS
  // ========================
  const loadWarehouseAssignments = async () => {
    try {
      setLoading(true);
      const assignments = await warehouseService.getMyWarehouseAssignments();
      setWarehouseAssignments(assignments);
    } catch (error) {
      console.error('❌ Error al cargar asignaciones de warehouse:', error);
    } finally {
      setLoading(false);
    }
  };

  const loadCartCount = async () => {
    try {
      const summary = await cartService.getCartSummary();
      setCartItemCount(summary.total_items || 0);
    } catch (error) {
      console.error('Error al cargar contador del carrito:', error);
      setCartItemCount(0);
    }
  };

  const handleLogout = () => {
    logout();
    navigate('/auth/login', { replace: true });
  };

  const handleGoToCart = () => {
    navigate('/seller/cart');
  };

  const handleViewProduct = (product: Product | ProductSimple) => {
    setSelectedProduct(product as Product);
    setIsDetailsOpen(true);
  };

  const handleHeaderSearchSubmit = () => {
    setHeaderFilterToken((prev) => prev + 1);
  };

  const handleHeaderCategoryChange = (value: number | '') => {
    setHeaderCategory(value);
    setHeaderFilterToken((prev) => prev + 1);
  };

  const handleHeaderStockChange = (value: StockFilter) => {
    setHeaderStock(value);
    setHeaderFilterToken((prev) => prev + 1);
  };

  const headerMenuItems: SellerHeaderMenuItem[] = [
    {
      id: 'products',
      label: 'Productos',
      onClick: () => setActiveSection('products'),
    },
    {
      id: 'orders',
      label: 'Órdenes',
      onClick: () => setActiveSection('orders'),
    },
    {
      id: 'cart',
      label: 'Carrito',
      onClick: handleGoToCart,
    },
    {
      id: 'logout',
      label: 'Salir',
      onClick: handleLogout,
    },
  ];

  // ========================
  // RENDER SECTIONS
  // ========================
  const renderProducts = () => (
    <div className="space-y-6">

      <div className="flex justify-between items-center">
        <div>
          <h2 className="text-3xl font-bold text-gray-900">Catálogo de Productos</h2>
        </div>
      </div>
      
    <Suspense fallback={<div className="text-center py-12">Cargando productos...</div>}>
        <ProductList
            onAddToCart={loadCartCount}
            onViewProduct={handleViewProduct}
            useAssignedWarehouse
            showFilters={true}
            pageSize={25}
            filterOverrides={filterOverrides}
            filterOverridesToken={headerFilterToken}
        />
      </Suspense>
    </div>
  );

  const renderOrders = () => (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <h2 className="text-3xl font-bold text-gray-900">Mis Órdenes</h2>
        <button
          onClick={() => setActiveSection('products')}
          className="px-4 py-2 text-gray-600 hover:text-gray-900 transition-colors"
        >
          ← Volver a Productos
        </button>
      </div>
      
      <Suspense fallback={<div className="text-center py-12">Cargando órdenes...</div>}>
        <OrderHistory />
      </Suspense>
    </div>
  );

  // ========================
  // RENDER
  // ========================
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="text-center">
          <div className="w-16 h-16 border-4 border-blue-600 border-t-transparent rounded-full animate-spin mx-auto mb-4"></div>
          <p className="text-gray-600">Cargando...</p>
        </div>
      </div>
    );
  }

  // Warning si no tiene bodegas asignadas
  if (warehouseAssignments.length === 0 && !canBypassWarehouse) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="bg-yellow-50 border-l-4 border-yellow-400 p-8 rounded-lg max-w-md">
          <div className="flex items-center space-x-4">
            <AlertCircle className="w-12 h-12 text-yellow-600" />
            <div>
              <h3 className="text-xl font-semibold text-yellow-900 mb-2">
                Sin Bodega Asignada
              </h3>
              <p className="text-yellow-700">
                No tienes ninguna bodega asignada. Por favor contacta a tu supervisor para que te asigne una ubicación.
              </p>
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-50 to-blue-50">
      <SellerHeader
        username={user?.username}
        menuItems={headerMenuItems}
        activeId={activeSection}
        showSearch
        searchValue={headerSearch}
        onSearchChange={setHeaderSearch}
        onSearchSubmit={handleHeaderSearchSubmit}
        categoryOptions={categories}
        selectedCategory={headerCategory}
        onCategoryChange={handleHeaderCategoryChange}
        stockFilter={headerStock}
        onStockChange={handleHeaderStockChange}
      />

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {activeSection === 'products' && renderProducts()}
        {activeSection === 'orders' && renderOrders()}
      </main>

      <ProductDetailsModal
        isOpen={isDetailsOpen}
        product={selectedProduct}
        onClose={() => setIsDetailsOpen(false)}
      />

      {/* Botón flotante del carrito */}
      <DraggableCartButton
        count={cartItemCount}
        onClick={() => navigate('/seller/cart')}
      />
    </div>
  );
};

export default SellerDashboardPage;
