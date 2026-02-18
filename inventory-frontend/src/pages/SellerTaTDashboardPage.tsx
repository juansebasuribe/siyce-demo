import React, { useState, useEffect, useCallback, useMemo, lazy, Suspense } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../shared/stores';
import warehouseService from '../shared/services/warehouseService';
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

const SellerTaTDashboardPage: React.FC = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  
  // State - Cambiar estado inicial a 'products' en lugar de 'overview'
  const [activeSection, setActiveSection] = useState<string>('products');
  const [cartItemCount, setCartItemCount] = useState(0);
  const [selectedWarehouse, setSelectedWarehouse] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [selectedProduct, setSelectedProduct] = useState<Product | null>(null);
  const [isDetailsOpen, setIsDetailsOpen] = useState(false);
  const [] = useState<string | null>(null);
  const [headerSearch, setHeaderSearch] = useState('');
  const [headerCategory, setHeaderCategory] = useState<number | ''>('');
  const [headerStock] = useState<StockFilter>('all');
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

  // ========================
  // HANDLERS
  // ========================
  const loadWarehouseAssignments = async () => {
    try {
      setLoading(true);
      const assignments = await warehouseService.getMyWarehouseAssignments();
      
      // Seleccionar automáticamente la primera bodega activa
      if (assignments.length > 0) {
        setSelectedWarehouse(assignments[0].warehouse);
      }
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


  const handleAddToCart = useCallback(() => {
    loadCartCount();
  }, []);

  const handleGoToCart = () => {
    navigate('/seller-tat/cart');
  };

  const handleLogout = () => {
    logout();
    navigate('/auth/login', { replace: true });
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

  const renderProducts = () => (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h2 className="text-3xl font-bold text-gray-900">Catálogo productos</h2>
        </div>
      </div>
      
      
      {/* Product List */}
      <Suspense fallback={
        <div className="text-center py-12">
          <div className="inline-block w-16 h-16 border-4 border-purple-600 border-t-transparent rounded-full animate-spin mb-4"></div>
          <p className="text-gray-600">Cargando productos...</p>
        </div>
      }>
        <ProductList 
          onAddToCart={handleAddToCart}
          onViewProduct={handleViewProduct}
          showFilters={true}
          pageSize={25}
          useAssignedWarehouse
          warehouseId={selectedWarehouse}
          filterOverrides={filterOverrides}
          filterOverridesToken={headerFilterToken}
        />
      </Suspense>
    </div>
  );

  const renderOrders = () => (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h2 className="text-3xl font-bold text-gray-900">Órdenes</h2>
          <p className="text-gray-600 mt-1">Historial de pedidos</p>
        </div>
        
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
          <div className="w-16 h-16 border-4 border-purple-600 border-t-transparent rounded-full animate-spin mx-auto mb-4"></div>
          <p className="text-gray-600">Cargando...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-50 via-purple-50 to-indigo-50">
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
      />

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {activeSection === 'products' && renderProducts()}
        {activeSection === 'orders' && renderOrders()}
      </main>

      {/* Botón flotante del carrito */}
      <DraggableCartButton
        count={cartItemCount}
        onClick={handleGoToCart}
      />

      <ProductDetailsModal
        isOpen={isDetailsOpen}
        product={selectedProduct}
        onClose={() => setIsDetailsOpen(false)}
        showWholesale={false}
      />
    </div>
  );
};

export default SellerTaTDashboardPage;
