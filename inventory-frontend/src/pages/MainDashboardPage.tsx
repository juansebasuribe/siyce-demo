import React, { useEffect, useMemo, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { AlertTriangle, LogOut, Package, ShoppingCart, X } from 'lucide-react';
import AdminTopNav from '../shared/components/layout/AdminTopNav';
import { useAuth } from '../shared/stores';
import { inventoryService } from '../features/products/services/inventoryService';
import { LocationManager, WarehouseAssignmentManager } from '../features/warehouse/components';

interface DashboardMetrics {
  totalProducts: number;
  totalOrders: number;
  pendingOrders: number;
  deliveredOrders: number;
}

interface DashboardInventoryItem {
  product_name: string;
  warehouse_name: string;
  current_stock: number;
  needs_restock?: boolean;
  overstock?: boolean;
  total_value?: number;
  unit_cost?: number;
}

const formatCurrency = (value: number) =>
  new Intl.NumberFormat('es-CO', {
    style: 'currency',
    currency: 'COP',
    maximumFractionDigits: 0,
    minimumFractionDigits: 0,
  }).format(Number.isFinite(value) ? value : 0);

const MainDashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const { logout } = useAuth();
  const [sectionModal, setSectionModal] = useState<'locations' | 'assignments' | null>(null);

  const [inventoryItems, setInventoryItems] = useState<DashboardInventoryItem[]>([]);
  const [inventoryLoading, setInventoryLoading] = useState(false);
  const [dashboardMetrics, setDashboardMetrics] = useState<DashboardMetrics>({
    totalProducts: 0,
    totalOrders: 0,
    pendingOrders: 0,
    deliveredOrders: 0,
  });

  useEffect(() => {
    const params = new URLSearchParams(location.search);
    const section = params.get('section');

    if (section === 'locations' || section === 'assignments') {
      setSectionModal(section);
      return;
    }
    setSectionModal(null);
  }, [location.search]);

  useEffect(() => {
    let mounted = true;
    const loadInventory = async () => {
      setInventoryLoading(true);
      try {
        const response = await inventoryService.getInventoryItems({ page_size: 1000 });
        if (mounted) {
          setInventoryItems(response.results || []);
          setDashboardMetrics(prev => ({
            ...prev,
            totalProducts: response.results?.length || 0,
          }));
        }
      } catch (error) {
        console.error('Error loading inventory items:', error);
        if (mounted) {
          setInventoryItems([]);
        }
      } finally {
        if (mounted) {
          setInventoryLoading(false);
        }
      }
    };

    loadInventory();
    return () => {
      mounted = false;
    };
  }, []);

  useEffect(() => {
    let mounted = true;
    const loadMetrics = async () => {
      try {
        const { dashboardService } = await import('../features/dashboard/services/dashboardService');
        const metrics = await dashboardService.getDashboardMetrics();
        if (mounted) {
          setDashboardMetrics({
            totalProducts: metrics.totalProducts,
            totalOrders: metrics.totalOrders,
            pendingOrders: metrics.pendingOrders,
            deliveredOrders: metrics.deliveredOrders,
          });
        }
      } catch (error) {
        console.error('Error loading dashboard metrics:', error);
      }
    };
    loadMetrics();
    return () => {
      mounted = false;
    };
  }, []);

  const inventorySummary = useMemo(() => {
    const lowStock = inventoryItems.filter(item => item.needs_restock).length;
    const outOfStock = inventoryItems.filter(item => item.current_stock === 0).length;
    const overStock = inventoryItems.filter(item => item.overstock).length;
    const normalStock = inventoryItems.filter(
      item => item.current_stock > 0 && !item.needs_restock && !item.overstock
    ).length;
    const totalValue = inventoryItems.reduce((sum, item) => {
      const value =
        typeof item.total_value === 'number'
          ? item.total_value
          : typeof item.unit_cost === 'number'
            ? item.unit_cost * (item.current_stock || 0)
            : 0;
      return sum + value;
    }, 0);

    const lowStockTop = inventoryItems
      .filter(item => item.needs_restock)
      .sort((a, b) => a.current_stock - b.current_stock)
      .slice(0, 5);

    const overStockTop = inventoryItems
      .filter(item => item.overstock)
      .sort((a, b) => b.current_stock - a.current_stock)
      .slice(0, 5);

    return {
      lowStock,
      outOfStock,
      overStock,
      normalStock,
      totalValue,
      lowStockTop,
      overStockTop,
    };
  }, [inventoryItems]);

  const inventoryStateChart = useMemo(() => {
    const total =
      inventorySummary.lowStock +
      inventorySummary.outOfStock +
      inventorySummary.overStock +
      inventorySummary.normalStock;
    const getPercent = (value: number) => (total > 0 ? (value / total) * 100 : 0);
    return [
      { label: 'Normal', value: inventorySummary.normalStock, color: 'bg-green-500', percent: getPercent(inventorySummary.normalStock) },
      { label: 'Stock bajo', value: inventorySummary.lowStock, color: 'bg-amber-500', percent: getPercent(inventorySummary.lowStock) },
      { label: 'Agotados', value: inventorySummary.outOfStock, color: 'bg-red-500', percent: getPercent(inventorySummary.outOfStock) },
      { label: 'Sobrestock', value: inventorySummary.overStock, color: 'bg-purple-500', percent: getPercent(inventorySummary.overStock) },
    ];
  }, [inventorySummary]);

  const handleCloseSectionModal = () => {
    setSectionModal(null);
    navigate('/panel');
  };

  return (
    <div className="min-h-screen bg-gray-50 admin-shell">
      <AdminTopNav />
      <div className="px-4 py-6 lg:px-8 space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-gray-900">Panel principal</h1>
            <p className="text-sm text-gray-500">Resumen ejecutivo del inventario</p>
          </div>
          <button
            type="button"
            onClick={() => {
              logout();
              navigate('/auth/login', { replace: true });
            }}
            className="inline-flex items-center gap-2 rounded-lg border border-gray-300 px-3 py-2 text-sm font-medium text-gray-600 hover:bg-gray-50"
          >
            <LogOut className="h-4 w-4" />
            Cerrar sesión
          </button>
        </div>

        {/* KPIs */}
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-5 gap-4">
          <div className="bg-white rounded-xl p-4 shadow-sm border border-gray-100">
            <p className="text-xs font-medium uppercase tracking-wide text-gray-500">Total productos</p>
            <p className="mt-1 text-2xl font-bold text-gray-900">{dashboardMetrics.totalProducts}</p>
          </div>
          <div className="bg-white rounded-xl p-4 shadow-sm border border-gray-100">
            <p className="text-xs font-medium uppercase tracking-wide text-gray-500">Stock bajo</p>
            <p className="mt-1 text-2xl font-bold text-amber-600">{inventorySummary.lowStock}</p>
          </div>
          <div className="bg-white rounded-xl p-4 shadow-sm border border-gray-100">
            <p className="text-xs font-medium uppercase tracking-wide text-gray-500">Agotados</p>
            <p className="mt-1 text-2xl font-bold text-red-600">{inventorySummary.outOfStock}</p>
          </div>
          <div className="bg-white rounded-xl p-4 shadow-sm border border-gray-100">
            <p className="text-xs font-medium uppercase tracking-wide text-gray-500">Sobrestock</p>
            <p className="mt-1 text-2xl font-bold text-purple-600">{inventorySummary.overStock}</p>
          </div>
          <div className="bg-white rounded-xl p-4 shadow-sm border border-gray-100">
            <p className="text-xs font-medium uppercase tracking-wide text-gray-500">Valor inventario</p>
            <p className="mt-1 text-2xl font-bold text-emerald-600">
              {formatCurrency(inventorySummary.totalValue)}
            </p>
          </div>
        </div>

        {/* Inventario por estado + alertas */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="bg-white rounded-xl p-6 shadow-sm border border-gray-100">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-semibold text-gray-900">Inventario por estado</h3>
              <span className="text-xs text-gray-500">
                {inventoryLoading ? 'Cargando...' : 'Actualizado'}
              </span>
            </div>
            <div className="space-y-3">
              {inventoryStateChart.map(item => (
                <div key={item.label} className="space-y-1">
                  <div className="flex items-center justify-between text-sm text-gray-600">
                    <span>{item.label}</span>
                    <span className="font-semibold text-gray-900">{item.value}</span>
                  </div>
                  <div className="h-2 rounded-full bg-gray-100">
                    <div
                      className={`h-2 rounded-full ${item.color}`}
                      style={{ width: `${Math.max(2, item.percent)}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="bg-white rounded-xl p-6 shadow-sm border border-gray-100">
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Alertas críticas</h3>
            <div className="grid gap-4">
              <div>
                <p className="text-sm font-semibold text-amber-600 mb-2">Top 5 stock bajo</p>
                {inventorySummary.lowStockTop.length === 0 ? (
                  <p className="text-sm text-gray-500">Sin alertas de stock bajo.</p>
                ) : (
                  <ul className="space-y-2 text-sm text-gray-700">
                    {inventorySummary.lowStockTop.map(item => (
                      <li key={`${item.product_name}-${item.warehouse_name}`} className="flex justify-between">
                        <span className="font-medium">{item.product_name}</span>
                        <span className="text-gray-500">
                          {item.current_stock} uds · {item.warehouse_name}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
              <div>
                <p className="text-sm font-semibold text-purple-600 mb-2">Top 5 sobrestock</p>
                {inventorySummary.overStockTop.length === 0 ? (
                  <p className="text-sm text-gray-500">Sin alertas de sobrestock.</p>
                ) : (
                  <ul className="space-y-2 text-sm text-gray-700">
                    {inventorySummary.overStockTop.map(item => (
                      <li key={`${item.product_name}-${item.warehouse_name}`} className="flex justify-between">
                        <span className="font-medium">{item.product_name}</span>
                        <span className="text-gray-500">
                          {item.current_stock} uds · {item.warehouse_name}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          </div>
        </div>

        {/* Órdenes */}
        <div className="bg-white rounded-xl p-6 shadow-sm border border-gray-100">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-lg font-semibold text-gray-900">Órdenes</h3>
              <p className="text-sm text-gray-500">Resumen rápido del flujo de ventas</p>
            </div>
            <button
              type="button"
              onClick={() => navigate('/panel/orders')}
              className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
            >
              <ShoppingCart className="h-4 w-4" />
              Ver órdenes
            </button>
          </div>
          <div className="mt-4 grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="rounded-lg border border-gray-100 p-4">
              <p className="text-xs text-gray-500 uppercase">Total</p>
              <p className="text-2xl font-bold text-gray-900">{dashboardMetrics.totalOrders}</p>
            </div>
            <div className="rounded-lg border border-gray-100 p-4">
              <p className="text-xs text-gray-500 uppercase">Pendientes</p>
              <p className="text-2xl font-bold text-amber-600">{dashboardMetrics.pendingOrders}</p>
            </div>
            <div className="rounded-lg border border-gray-100 p-4">
              <p className="text-xs text-gray-500 uppercase">Entregadas</p>
              <p className="text-2xl font-bold text-green-600">{dashboardMetrics.deliveredOrders}</p>
            </div>
          </div>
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
    </div>
  );
};

export default MainDashboardPage;
