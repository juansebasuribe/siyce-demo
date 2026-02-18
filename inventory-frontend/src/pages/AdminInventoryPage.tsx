// src/pages/panelInventoryPage.tsx

import React, { useState, useEffect, useCallback, useRef, useMemo } from 'react';
import {
  RefreshCw,
  Package,
  Filter,
  Search,
  //ArrowLeft,
  Home,
  TrendingDown,
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  ArrowUpCircle,
  ArrowDownCircle,
  MoreVertical,
  Warehouse,
  Download
} from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { inventoryService } from '../features/products/services/inventoryService';
import warehouseService from '../shared/services/warehouseService';
import AdminTopNav from '../shared/components/layout/AdminTopNav';
import { MovementModal } from '../shared/components/modals/MovementModal';
import type { MovementType, InventoryItem, Location } from '../shared/components/modals/MovementModal';

const ITEMS_PER_PAGE = 15;

// Colores corporativos TITA
const COLORS = {
  primary: 'bg-blue-600 hover:bg-blue-700 text-white',
  secondary: 'bg-gray-600 hover:bg-gray-700 text-white',
  success: 'bg-green-600 hover:bg-green-700 text-white',
  warning: 'bg-amber-500 hover:bg-amber-600 text-white',
  danger: 'bg-red-600 hover:bg-red-700 text-white',
  card: 'bg-white border border-gray-200 rounded-xl shadow-sm',
  badge: {
    green: 'bg-green-100 text-green-700',
    amber: 'bg-amber-100 text-amber-700',
    red: 'bg-red-100 text-red-700'
  }
};

// ========================================
// COMPONENTE PRINCIPAL
// ========================================

export const AdminInventoryPage: React.FC = () => {
  const navigate = useNavigate();
  const toastTimerRef = useRef<number | null>(null);
  const filtersDebounceRef = useRef<number | null>(null);

  // Estados principales
  const [inventoryItems, setInventoryItems] = useState<InventoryItem[]>([]);
  const [locations, setLocations] = useState<Location[]>([]);
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState(false);

  // Filtros
  const [searchTerm, setSearchTerm] = useState('');
  const [filterLocation, setFilterLocation] = useState('');
  const [filterStock, setFilterStock] = useState<'all' | 'low' | 'out' | 'over' | 'normal'>('all');

  // Paginación
  const [currentPage, setCurrentPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalCount, setTotalCount] = useState(0);
  const [sortKey, setSortKey] = useState<'product' | 'location' | 'stock' | 'minmax' | 'status'>('product');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('asc');

  // Modal
  const [showMovementModal, setShowMovementModal] = useState(false);
  const [movementType, setMovementType] = useState<MovementType>('entry');
  const [selectedItem, setSelectedItem] = useState<InventoryItem | undefined>();
  const [isModalTransitioning, setIsModalTransitioning] = useState(false);
  const [openActionId, setOpenActionId] = useState<number | null>(null);
  const [openHeaderActions, setOpenHeaderActions] = useState(false);

  // Toast
  const [toast, setToast] = useState<{ type: 'success' | 'error'; message: string } | null>(null);

  // Estadísticas
  const [stats, setStats] = useState({
    totalItems: 0,
    lowStock: 0,
    outOfStock: 0,
    normalStock: 0,
    overStock: 0,
    totalValue: 0
  });

const formatNumber = (value: number): string =>
  new Intl.NumberFormat('es-CO', { maximumFractionDigits: 0 }).format(value);


  // ========================================
  // CARGA DE DATOS CON CACHÉ
  // ========================================

  const fetchInventoryPage = useCallback(async (page = 1) => {
    setLoading(true);
    try {
      // Cargar inventario primero
      const inventoryFilters: Parameters<typeof inventoryService.getInventoryItems>[0] = {
        page,
        page_size: ITEMS_PER_PAGE,
        search: searchTerm.trim() || undefined,
        warehouse: filterLocation || undefined,
        low_stock: filterStock === 'low',
        overstock: filterStock === 'over',
        out_of_stock: filterStock === 'out'
      };

      const [inventoryResponse, locationsResponse] = await Promise.all([
        inventoryService.getInventoryItems(inventoryFilters),
        warehouseService.getLocations()
          .catch(() => [])
      ]);

      const items = inventoryResponse.results || [];
      setInventoryItems(items);
      setTotalPages(inventoryResponse.total_pages || 1);
      setTotalCount(inventoryResponse.count || items.length);

      const locationList = (locationsResponse || []).map((l: any) => ({
        id: l.id,
        code: l.code,
        name: l.name
      }));
      setLocations(locationList);
    } catch (error) {
      console.error('Error al cargar datos:', error);
    } finally {
      setLoading(false);
    }
  }, [filterLocation, filterStock, searchTerm]);

  const handleExportInventory = async () => {
    setExporting(true);
    try {
      await inventoryService.downloadInventoryExport();
    } catch (error) {
      console.error('Error al exportar inventario:', error);
    } finally {
      setExporting(false);
    }
  };


  useEffect(() => {
    if (!openActionId) return;
    const handleClickOutside = (event: MouseEvent) => {
      const target = event.target as HTMLElement;
      if (target.closest('[data-inventory-actions="true"]')) {
        return;
      }
      setOpenActionId(null);
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [openActionId]);

  useEffect(() => {
    if (!openHeaderActions) return;
    const handleClickOutside = (event: MouseEvent) => {
      const target = event.target as HTMLElement;
      if (target.closest('[data-inventory-header-actions="true"]')) {
        return;
      }
      setOpenHeaderActions(false);
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [openHeaderActions]);

  useEffect(() => {
    void fetchInventoryPage(currentPage);
  }, [currentPage, fetchInventoryPage]);

  const loadGlobalStats = useCallback(async () => {
    try {
      const statsResponse = await inventoryService.getInventoryStats();
      const toSafeNumber = (value: number | string | undefined | null) => {
        const parsed = Number(value);
        return Number.isFinite(parsed) ? parsed : 0;
      };
      const total = toSafeNumber(statsResponse.total_items);
      const lowStock = toSafeNumber(statsResponse.low_stock_items);
      const overStock = toSafeNumber(statsResponse.overstock_items);
      const outOfStock = toSafeNumber(statsResponse.out_of_stock_items);
      const normalStock = Math.max(0, total - lowStock - overStock - outOfStock);
      setStats({
        totalItems: total,
        lowStock,
        outOfStock,
        normalStock,
        overStock,
        totalValue: toSafeNumber(statsResponse.total_value)
      });
    } catch (error) {
      console.error('Error al cargar estadísticas globales:', error);
    }
  }, []);

  useEffect(() => {
    void loadGlobalStats();
  }, [loadGlobalStats]);

  useEffect(() => {
    if (filtersDebounceRef.current) {
      window.clearTimeout(filtersDebounceRef.current);
    }
    filtersDebounceRef.current = window.setTimeout(() => {
      setCurrentPage(1);
    }, 300);

    return () => {
      if (filtersDebounceRef.current) {
        window.clearTimeout(filtersDebounceRef.current);
      }
    };
  }, [searchTerm, filterLocation, filterStock]);

  // ========================================
  // FILTRADO Y PAGINACIÓN
  // ========================================

  const filteredItems = useMemo(() => {
    switch (filterStock) {
      case 'out':
        return inventoryItems.filter(item => item.current_stock === 0);
      case 'low':
        return inventoryItems.filter(
          item => item.needs_restock && item.current_stock > 0
        );
      case 'over':
        return inventoryItems.filter(item => item.overstock);
      case 'normal':
        return inventoryItems.filter(
          item => item.current_stock > 0 && !item.needs_restock && !item.overstock
        );
      default:
        return inventoryItems;
    }
  }, [inventoryItems, filterStock]);


  // ========================================
  // HANDLERS
  // ========================================

  const handleOpenMovementModal = (type: MovementType, item?: InventoryItem) => {
    // Prevenir apertura si hay una transición en proceso
    if (isModalTransitioning) return;

    setIsModalTransitioning(true);
    setMovementType(type);
    setSelectedItem(item);
    
    // Delay corto para permitir que el estado se actualice
    setTimeout(() => {
      setShowMovementModal(true);
      setIsModalTransitioning(false);
    }, 100);
  };

  const handleMovementSuccess = () => {
    // El modal ya se cerró en handleSubmit, solo limpiar estado y recargar
    setSelectedItem(undefined);
    setIsModalTransitioning(false);
    setShowMovementModal(false); // Asegurar que esté cerrado
    
    // Recargar datos
    void fetchInventoryPage(currentPage);

    void loadGlobalStats();
    setToast({ type: 'success', message: 'Movimiento registrado correctamente.' });
    if (toastTimerRef.current) {
      window.clearTimeout(toastTimerRef.current);
    }
    toastTimerRef.current = window.setTimeout(() => setToast(null), 3000);
  };

  const handleCloseModal = () => {
    setIsModalTransitioning(true);
    setShowMovementModal(false);
    
    // Esperar a que el modal se cierre antes de limpiar el estado
    setTimeout(() => {
      setSelectedItem(undefined);
      setIsModalTransitioning(false);
    }, 300);
  };

  const handleClearFilters = () => {
    setSearchTerm('');
    setFilterLocation('');
    setFilterStock('all');
  };

  const toggleSort = (key: 'product' | 'location' | 'stock' | 'minmax' | 'status') => {
    if (sortKey === key) {
      setSortDir(prev => (prev === 'asc' ? 'desc' : 'asc'));
      return;
    }
    setSortKey(key);
    setSortDir('asc');
  };

  const handleNotify = (type: 'success' | 'error', message: string) => {
    setToast({ type, message });
    if (toastTimerRef.current) {
      window.clearTimeout(toastTimerRef.current);
    }
    toastTimerRef.current = window.setTimeout(() => setToast(null), 3500);
  };

  const getStockBadge = (item: InventoryItem) => {
    if (item.current_stock === 0) {
      return { label: 'Agotado', className: COLORS.badge.red };
    }
    if (item.needs_restock) {
      return { label: 'Stock bajo', className: COLORS.badge.amber };
    }
    if (item.overstock) {
      return { label: 'Sobrestock', className: COLORS.badge.amber };
    }
    return { label: 'Normal', className: COLORS.badge.green };
  };

  const hasActiveFilters = Boolean(searchTerm || filterLocation || filterStock !== 'all');

  const sortedItems = [...filteredItems].sort((a, b) => {
    const dir = sortDir === 'asc' ? 1 : -1;
    if (sortKey === 'product') {
      return a.product_name.localeCompare(b.product_name) * dir;
    }
    if (sortKey === 'location') {
      return a.warehouse_name.localeCompare(b.warehouse_name) * dir;
    }
    if (sortKey === 'stock') {
      return (a.current_stock - b.current_stock) * dir;
    }
    if (sortKey === 'minmax') {
      const aMin = a.minimum_stock ?? 0;
      const bMin = b.minimum_stock ?? 0;
      if (aMin !== bMin) return (aMin - bMin) * dir;
      const aMax = a.maximum_stock ?? 0;
      const bMax = b.maximum_stock ?? 0;
      return (aMax - bMax) * dir;
    }
    const aStatus = getStockBadge(a).label;
    const bStatus = getStockBadge(b).label;
    return aStatus.localeCompare(bStatus) * dir;
  });

  const paginatedItems = sortedItems;

  // ========================================
  // RENDER
  // ========================================

  return (
    <div className="min-h-screen bg-gray-50 admin-shell">
      <AdminTopNav />
      <div className="px-4 py-6 lg:px-8">
      {/* Header */}
      <div className={`mb-6 ${COLORS.card} p-6`}>
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="space-y-3">
            <div className="flex flex-wrap items-center gap-2 text-sm text-gray-500">
              <button
                type="button"
                onClick={() => navigate('/panel')}
                className="inline-flex items-center gap-1 transition-colors hover:text-gray-900"
              >
                <Home className="h-4 w-4" />
                Inicio
              </button>
              <span className="text-gray-300">/</span>
              <span className="font-medium text-gray-700">Control de Inventario</span>
            </div>
            <div>
              <h1 className="text-2xl font-bold text-gray-900">Inventario</h1>
              <p className="mt-1 text-sm text-gray-500">
                Gestiona entradas, salidas y movimientos de inventario
              </p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => fetchInventoryPage(currentPage)}
              disabled={loading}
              className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition-colors ${COLORS.secondary} disabled:opacity-50`}
            >
              <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
              Actualizar
            </button>
            <button
              type="button"
              onClick={handleExportInventory}
              disabled={exporting}
              className="inline-flex items-center gap-2 rounded-lg border border-emerald-600 px-4 py-2 text-sm font-medium text-emerald-600 transition-colors hover:bg-emerald-50 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Download className="h-4 w-4" />
              {exporting ? 'Descargando...' : 'Descargar Excel'}
            </button>
            <div className="relative" data-inventory-header-actions="true">
              <button
                type="button"
                onClick={() => setOpenHeaderActions(prev => !prev)}
                disabled={isModalTransitioning}
                className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-medium shadow-sm transition-colors ${COLORS.primary} disabled:opacity-50 disabled:cursor-not-allowed`}
              >
                <Package className="h-4 w-4" />
                Nuevo movimiento
              </button>
              {openHeaderActions && (
                <div className="absolute right-0 top-11 z-10 w-56 rounded-lg border border-gray-200 bg-white shadow-lg">
                  <button
                    type="button"
                    onClick={() => {
                      setOpenHeaderActions(false);
                      handleOpenMovementModal('entry');
                    }}
                    className="flex w-full items-center gap-2 px-4 py-2 text-left text-sm hover:bg-gray-50"
                  >
                    <ArrowDownCircle className="h-4 w-4 text-green-600" />
                    Nueva entrada
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setOpenHeaderActions(false);
                      handleOpenMovementModal('exit');
                    }}
                    className="flex w-full items-center gap-2 px-4 py-2 text-left text-sm hover:bg-gray-50"
                  >
                    <ArrowUpCircle className="h-4 w-4 text-red-600" />
                    Nueva salida
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setOpenHeaderActions(false);
                      handleOpenMovementModal('transfer');
                    }}
                    className="flex w-full items-center gap-2 px-4 py-2 text-left text-sm hover:bg-gray-50"
                  >
                    <Warehouse className="h-4 w-4 text-amber-600" />
                    Nueva transferencia
                  </button>
                </div>
              )}
            </div>
            <button
              type="button"
              onClick={() => navigate('/panel/inventory-movements')}
              className={`inline-flex items-center gap-2 rounded-lg border px-4 py-2 text-sm font-medium transition-colors border-blue-600 text-blue-600 hover:bg-blue-50`}
            >
              Historial movimientos
            </button>
          </div>
        </div>
      </div>

      {/* Stats Cards */}
      <div className="mb-6 grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <button
          type="button"
          onClick={() => setFilterStock('out')}
          className={COLORS.card + ' p-5 text-left transition-shadow hover:shadow-md'}
        >
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs font-medium uppercase tracking-wide text-gray-500">Agotados</p>
              <p className="mt-1 text-2xl font-bold text-red-600">{stats.outOfStock}</p>
            </div>
            <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-red-100">
              <AlertTriangle className="h-6 w-6 text-red-600" />
            </div>
          </div>
        </button>

        <button
          type="button"
          onClick={() => setFilterStock('low')}
          className={COLORS.card + ' p-5 text-left transition-shadow hover:shadow-md'}
        >
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs font-medium uppercase tracking-wide text-gray-500">Stock Bajo</p>
              <p className="mt-1 text-2xl font-bold text-amber-600">{stats.lowStock}</p>
            </div>
            <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-amber-100">
              <TrendingDown className="h-6 w-6 text-amber-600" />
            </div>
          </div>
        </button>

        <button
          type="button"
          onClick={() => setFilterStock('normal')}
          className={COLORS.card + ' p-5 text-left transition-shadow hover:shadow-md'}
        >
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs font-medium uppercase tracking-wide text-gray-500">Stock Normal</p>
              <p className="mt-1 text-2xl font-bold text-green-600">{stats.normalStock}</p>
            </div>
            <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-green-100">
              <Package className="h-6 w-6 text-green-600" />
            </div>
          </div>
        </button>

        <button
          type="button"
          onClick={() => setFilterStock('over')}
          className={COLORS.card + ' p-5 text-left transition-shadow hover:shadow-md'}
        >
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs font-medium uppercase tracking-wide text-gray-500">Sobrestock</p>
              <p className="mt-1 text-2xl font-bold text-amber-600">{stats.overStock}</p>
            </div>
            <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-amber-100">
              <AlertTriangle className="h-6 w-6 text-amber-600" />
            </div>
          </div>
        </button>
      </div>

      {/* Filters */}
      <div className={`mb-6 ${COLORS.card} p-6`}>
        <div className="flex flex-col gap-4 md:flex-row md:items-center">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400" />
            <input
              type="search"
              value={searchTerm}
              onChange={e => setSearchTerm(e.target.value)}
              placeholder="Buscar por producto, código o ubicación..."
              className="w-full rounded-lg border border-gray-300 py-2 pl-10 pr-3 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
            />
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <div className="flex items-center gap-2 rounded-lg border border-gray-200 bg-gray-50 px-3 py-2 text-sm">
              <Filter className="h-4 w-4 text-gray-500" />
              <span className="font-medium text-gray-600">Filtros</span>
            </div>
            <select
              value={filterLocation}
              onChange={e => setFilterLocation(e.target.value)}
              className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
            >
              <option value="">Todas las ubicaciones</option>
              {locations.map(location => (
                <option key={location.code} value={location.code}>
                  {location.name}
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={handleClearFilters}
              disabled={!hasActiveFilters}
              className="rounded-lg border border-gray-300 px-3 py-2 text-sm font-medium text-gray-600 transition-colors hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-50"
            >
              Limpiar
            </button>
          </div>
        </div>

        <div className="mt-4 flex flex-wrap gap-2">
          {[
            { value: 'all' as const, label: 'Todos' },
            { value: 'low' as const, label: 'Stock bajo' },
            { value: 'out' as const, label: 'Agotados' },
            { value: 'normal' as const, label: 'Stock normal' },
            { value: 'over' as const, label: 'Sobrestock' }
          ].map(option => (
            <button
              key={option.value}
              type="button"
              onClick={() => setFilterStock(option.value)}
              className={`rounded-full px-4 py-2 text-xs font-semibold transition-colors ${
                filterStock === option.value
                  ? 'bg-blue-600 text-white shadow-sm'
                  : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
              }`}
            >
              {option.label}
            </button>
          ))}
        </div>
      </div>

      {/* Table */}
      <div className={COLORS.card}>
        {loading ? (
          <div className="flex items-center justify-center py-12">
            <Package className="h-8 w-8 animate-spin text-blue-600" />
          </div>
        ) : paginatedItems.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-12 text-center">
            <Package className="h-12 w-12 text-gray-300" />
            <h3 className="mt-4 text-lg font-semibold text-gray-900">No se encontraron items</h3>
            <p className="mt-2 text-sm text-gray-500">
              Ajusta los filtros o registra un nuevo movimiento.
            </p>
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[900px]">
                <thead className="bg-gray-50 text-left text-xs font-semibold uppercase tracking-wide text-gray-600">
                  <tr>
                    <th className="px-6 py-4">
                      <button
                        type="button"
                        onClick={() => toggleSort('product')}
                        className="inline-flex items-center gap-2 text-left text-xs font-semibold uppercase tracking-wide text-gray-600"
                      >
                        Producto
                        <span className="text-[10px] text-gray-400">
                          {sortKey === 'product' ? (sortDir === 'asc' ? '▲' : '▼') : '↕'}
                        </span>
                      </button>
                    </th>
                    <th className="px-6 py-4">
                      <button
                        type="button"
                        onClick={() => toggleSort('location')}
                        className="inline-flex items-center gap-2 text-left text-xs font-semibold uppercase tracking-wide text-gray-600"
                      >
                        Ubicación
                        <span className="text-[10px] text-gray-400">
                          {sortKey === 'location' ? (sortDir === 'asc' ? '▲' : '▼') : '↕'}
                        </span>
                      </button>
                    </th>
                    <th className="px-6 py-4">
                      <button
                        type="button"
                        onClick={() => toggleSort('stock')}
                        className="inline-flex items-center gap-2 text-left text-xs font-semibold uppercase tracking-wide text-gray-600"
                      >
                        Stock Actual
                        <span className="text-[10px] text-gray-400">
                          {sortKey === 'stock' ? (sortDir === 'asc' ? '▲' : '▼') : '↕'}
                        </span>
                      </button>
                    </th>
                    <th className="px-6 py-4">
                      <button
                        type="button"
                        onClick={() => toggleSort('minmax')}
                        className="inline-flex items-center gap-2 text-left text-xs font-semibold uppercase tracking-wide text-gray-600"
                      >
                        Min / Max
                        <span className="text-[10px] text-gray-400">
                          {sortKey === 'minmax' ? (sortDir === 'asc' ? '▲' : '▼') : '↕'}
                        </span>
                      </button>
                    </th>
                    <th className="px-6 py-4">Ubicación Física</th>
                    <th className="px-6 py-4">
                      <button
                        type="button"
                        onClick={() => toggleSort('status')}
                        className="inline-flex items-center gap-2 text-left text-xs font-semibold uppercase tracking-wide text-gray-600"
                      >
                        Estado
                        <span className="text-[10px] text-gray-400">
                          {sortKey === 'status' ? (sortDir === 'asc' ? '▲' : '▼') : '↕'}
                        </span>
                      </button>
                    </th>
                    <th className="px-6 py-4 text-right">Acciones</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {paginatedItems.map((item, index) => {
                    const badge = getStockBadge(item);
                    const shouldDropUp = index >= paginatedItems.length - 2;
                    return (
                      <tr key={item.id} className="transition-colors hover:bg-gray-50/60">
                        <td className="px-6 py-4">
                          <div>
                            <p className="font-semibold text-gray-900">{item.product_name}</p>
                            <p className="text-xs text-gray-500">{item.product_code}</p>
                          </div>
                        </td>
                        <td className="px-6 py-4">
                          <div>
                            <p className="font-medium text-gray-900">{item.warehouse_name}</p>
                            <p className="text-xs text-gray-500">{item.warehouse_code}</p>
                          </div>
                        </td>
                        <td className="px-6 py-4">
                          <span className="text-lg font-bold text-gray-900">{formatNumber(item.current_stock)}</span>
                        </td>
                        <td className="px-6 py-4 text-sm text-gray-600">
                          <div className="flex flex-col gap-0.5">
                            {/* Mostrar 0 correctamente: antes se ocultaba por usar || '-' */}
                            <span>
                              Min:{' '}
                              {item.minimum_stock !== null && item.minimum_stock !== undefined
                                ? item.minimum_stock
                                : '-'}
                            </span>
                            <span>
                              Max:{' '}
                              {item.maximum_stock !== null && item.maximum_stock !== undefined
                                ? item.maximum_stock
                                : '-'}
                            </span>
                          </div>
                        </td>
                        <td className="px-6 py-4 text-xs text-gray-600">
                          {item.flooor || item.aisle || item.shelf || item.bin || item.columnn ? (
                            <div className="flex flex-wrap gap-1">
                              {item.flooor && (
                                <span className="rounded bg-gray-100 px-2 py-0.5">PI: {item.flooor}</span>
                              )}
                              {item.aisle && (
                                <span className="rounded bg-gray-100 px-2 py-0.5">PA: {item.aisle}</span>
                              )}
                              {item.shelf && (
                                <span className="rounded bg-gray-100 px-2 py-0.5">E: {item.shelf}</span>
                              )}
                              {item.bin && (
                                <span className="rounded bg-gray-100 px-2 py-0.5">F: {item.bin}</span>
                              )}
                              {item.columnn && (
                                <span className="rounded bg-gray-100 px-2 py-0.5">C: {item.columnn}</span>
                              )}
                            </div>
                          ) : (
                            <span className="text-gray-400">-</span>
                          )}
                        </td>
                        <td className="px-6 py-4">
                          <span className={`inline-flex rounded-full px-3 py-1 text-xs font-semibold ${badge.className}`}>
                            {badge.label}
                          </span>
                        </td>
                        <td className="px-6 py-4">
                          <div className="relative flex justify-end" data-inventory-actions="true">
                            <button
                              type="button"
                              onClick={() => setOpenActionId(openActionId === item.id ? null : item.id)}
                              className="inline-flex items-center rounded-lg border border-gray-300 p-2 text-gray-600 transition-colors hover:bg-gray-50"
                              title="Acciones"
                            >
                              <MoreVertical className="h-4 w-4" />
                            </button>
                            {openActionId === item.id && (
                              <div
                                className={`absolute right-0 z-10 w-44 rounded-lg border border-gray-200 bg-white shadow-lg ${
                                  shouldDropUp ? 'bottom-10' : 'top-10'
                                }`}
                              >
                                <button
                                  type="button"
                                  onClick={() => {
                                    setOpenActionId(null);
                                    handleOpenMovementModal('entry', item);
                                  }}
                                  className="w-full px-4 py-2 text-left text-sm hover:bg-gray-50"
                                >
                                  Entrada
                                </button>
                                <button
                                  type="button"
                                  onClick={() => {
                                    setOpenActionId(null);
                                    handleOpenMovementModal('exit', item);
                                  }}
                                  disabled={item.current_stock === 0}
                                  className="w-full px-4 py-2 text-left text-sm hover:bg-gray-50 disabled:cursor-not-allowed disabled:text-gray-400"
                                >
                                  Salida
                                </button>
                                <button
                                  type="button"
                                  onClick={() => {
                                    setOpenActionId(null);
                                    handleOpenMovementModal('transfer', item);
                                  }}
                                  className="w-full px-4 py-2 text-left text-sm hover:bg-gray-50"
                                >
                                  Transferencia
                                </button>
                              </div>
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            {/* Pagination */}
            {totalPages > 1 && (
              <div className="flex items-center justify-between border-t border-gray-200 px-6 py-4">
                <div className="text-sm text-gray-600">
                  Mostrando{' '}
                  <span className="font-semibold">{totalCount === 0 ? 0 : (currentPage - 1) * ITEMS_PER_PAGE + 1}</span> a{' '}
                  <span className="font-semibold">
                    {totalCount === 0 ? 0 : Math.min(currentPage * ITEMS_PER_PAGE, totalCount)}
                  </span>{' '}
                  de <span className="font-semibold">{totalCount}</span> items
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setCurrentPage(p => Math.max(1, p - 1))}
                    disabled={currentPage === 1}
                    className="inline-flex items-center rounded-lg border border-gray-300 p-2 transition-colors hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    <ChevronLeft className="h-4 w-4" />
                  </button>
                  <span className="text-sm text-gray-600">
                    Página {currentPage} de {totalPages}
                  </span>
                  <button
                    type="button"
                    onClick={() => setCurrentPage(p => Math.min(totalPages, p + 1))}
                    disabled={currentPage === totalPages}
                    className="inline-flex items-center rounded-lg border border-gray-300 p-2 transition-colors hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    <ChevronRight className="h-4 w-4" />
                  </button>
                </div>
              </div>
            )}
          </>
        )}
      </div>

      {/* Modal de Movimiento - Siempre montado pero controlado por isOpen */}
      <MovementModal
        isOpen={showMovementModal}
        onClose={handleCloseModal}
        onSuccess={handleMovementSuccess}
        onNotify={handleNotify}
        type={movementType}
        item={selectedItem}
        locations={locations}
      />

      {toast && (
        <div className="fixed bottom-6 right-6 z-50">
          <div
            className={`rounded-lg px-4 py-3 text-sm font-medium shadow-lg ${
              toast.type === 'success'
                ? 'bg-green-600 text-white'
                : 'bg-red-600 text-white'
            }`}
          >
            {toast.message}
          </div>
        </div>
      )}
      </div>
    </div>
  );
};

export default AdminInventoryPage;

