// src/pages/AdminInventoryMovementsPage.tsx

import React, { useCallback, useEffect, useState } from 'react';
import {
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  Filter,
  Home,
  Package,
  RefreshCw,
  Search
} from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { inventoryService } from '../features/products/services/inventoryService';
import AdminTopNav from '../shared/components/layout/AdminTopNav';

// ========================================
// TIPOS Y CONSTANTES
// ========================================

type MovementType = 'entry' | 'exit' | 'transfer' | 'adjustment';

type MovementFilter = 'all' | 'entry' | 'exit' | 'transfer' | 'adjustment';

interface InventoryMovement {
  id: number;
  movement_code?: string;
  movement_type?: MovementType;
  movement_type_display?: string;
  product_name?: string;
  product_barcode?: string;
  from_location_name?: string;
  to_location_name?: string;
  quantity?: number;
  reference_number?: string;
  notes?: string;
  creation_date?: string;
}

const PAGE_SIZE = 20;

const COLORS = {
  primary: 'bg-blue-600 hover:bg-blue-700 text-white',
  secondary: 'bg-gray-600 hover:bg-gray-700 text-white',
  card: 'bg-white border border-gray-200 rounded-xl shadow-sm',
};

const getMovementLabel = (type?: MovementType) => {
  switch (type) {
    case 'entry':
      return 'Entrada';
    case 'exit':
      return 'Salida';
    case 'transfer':
      return 'Transferencia';
    case 'adjustment':
      return 'Ajuste';
    default:
      return 'Movimiento';
  }
};

const formatMovementDate = (value?: string) => {
  if (!value) return '-';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString('es-CO');
};

// ========================================
// COMPONENTE PRINCIPAL
// ========================================

const AdminInventoryMovementsPage: React.FC = () => {
  const navigate = useNavigate();

  const [movements, setMovements] = useState<InventoryMovement[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [searchTerm, setSearchTerm] = useState('');
  const [movementFilter, setMovementFilter] = useState<MovementFilter>('all');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');

  const [currentPage, setCurrentPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalCount, setTotalCount] = useState(0);
  const [sortKey, setSortKey] = useState<'date' | 'type' | 'origin' | 'quantity'>('date');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc');

  const loadMovements = useCallback(async () => {
    setLoading(true);
    setError(null);
    const orderingMap: Record<typeof sortKey, string> = {
      date: 'creation_date',
      type: 'movement_type',
      origin: 'from_location__name',
      quantity: 'quantity',
    };
    const orderingField = orderingMap[sortKey];
    const ordering = sortDir === 'asc' ? orderingField : `-${orderingField}`;
    try {
      const response = await inventoryService.getInventoryMovements({
        search: searchTerm.trim() || undefined,
        movement_type: movementFilter === 'all' ? undefined : movementFilter,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
        ordering,
        page: currentPage,
        page_size: PAGE_SIZE,
      });
      setMovements(response.results || []);
      setTotalCount(response.count || 0);
      setTotalPages(Math.max(1, Math.ceil((response.count || 0) / PAGE_SIZE)));
    } catch (err) {
      console.error('Error al cargar movimientos:', err);
      setError('No se pudieron cargar los movimientos.');
    } finally {
      setLoading(false);
    }
  }, [searchTerm, movementFilter, dateFrom, dateTo, currentPage, sortKey, sortDir]);

  useEffect(() => {
    void loadMovements();
  }, [loadMovements]);

  const handleClearFilters = () => {
    setSearchTerm('');
    setMovementFilter('all');
    setDateFrom('');
    setDateTo('');
    setCurrentPage(1);
    setSortKey('date');
    setSortDir('desc');
  };

  const toggleSort = (key: 'date' | 'type' | 'origin' | 'quantity') => {
    if (sortKey === key) {
      setSortDir(prev => (prev === 'asc' ? 'desc' : 'asc'));
      setCurrentPage(1);
      return;
    }
    setSortKey(key);
    setSortDir('desc');
    setCurrentPage(1);
  };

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
              <button
                type="button"
                onClick={() => navigate('/panel/inventory')}
                className="inline-flex items-center gap-1 transition-colors hover:text-gray-900"
              >
                Inventario
              </button>
              <span className="text-gray-300">/</span>
              <span className="font-medium text-gray-700">Historial de movimientos</span>
            </div>
            <div>
              <h1 className="text-2xl font-bold text-gray-900">Historial de movimientos</h1>
              <p className="mt-1 text-sm text-gray-500">
                Consulta entradas, salidas, transferencias y ajustes
              </p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => navigate('/panel/inventory')}
              className="inline-flex items-center gap-2 rounded-lg border px-4 py-2 text-sm font-medium transition-colors border-blue-600 text-blue-600 hover:bg-blue-50"
            >
              <ArrowLeft className="h-4 w-4" />
              Volver a inventario
            </button>
            <button
              type="button"
              onClick={loadMovements}
              disabled={loading}
              className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition-colors ${COLORS.secondary} disabled:opacity-50`}
            >
              <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
              Actualizar
            </button>
          </div>
        </div>
      </div>

      {/* Filters */}
      <div className={`mb-6 ${COLORS.card} p-6`}>
        <div className="flex flex-col gap-4 md:flex-row md:items-center">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400" />
            <input
              type="search"
              value={searchTerm}
              onChange={e => {
                setSearchTerm(e.target.value);
                setCurrentPage(1);
              }}
              placeholder="Buscar por producto, codigo, ubicacion o referencia..."
              className="w-full rounded-lg border border-gray-300 py-2 pl-10 pr-3 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
            />
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <div className="flex flex-col">
              <label className="text-[11px] font-medium uppercase text-gray-500">Desde</label>
              <input
                type="date"
                value={dateFrom}
                onChange={e => {
                  setDateFrom(e.target.value);
                  setCurrentPage(1);
                }}
                className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
              />
            </div>
            <div className="flex flex-col">
              <label className="text-[11px] font-medium uppercase text-gray-500">Hasta</label>
              <input
                type="date"
                value={dateTo}
                onChange={e => {
                  setDateTo(e.target.value);
                  setCurrentPage(1);
                }}
                className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
              />
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <div className="flex items-center gap-2 rounded-lg border border-gray-200 bg-gray-50 px-3 py-2 text-sm">
              <Filter className="h-4 w-4 text-gray-500" />
              <span className="font-medium text-gray-600">Filtros</span>
            </div>
            <button
              type="button"
              onClick={handleClearFilters}
              className="rounded-lg border border-gray-300 px-3 py-2 text-sm font-medium text-gray-600 transition-colors hover:bg-gray-50"
            >
              Limpiar
            </button>
          </div>
        </div>

        <div className="mt-4 flex flex-wrap gap-2">
          {([
            { value: 'all', label: 'Todos' },
            { value: 'entry', label: 'Entradas' },
            { value: 'exit', label: 'Salidas' },
            { value: 'transfer', label: 'Transferencias' },
            { value: 'adjustment', label: 'Ajustes' }
          ] as const).map(option => (
            <button
              key={option.value}
              type="button"
              onClick={() => {
                setMovementFilter(option.value);
                setCurrentPage(1);
              }}
              className={`rounded-full px-4 py-2 text-xs font-semibold transition-colors ${
                movementFilter === option.value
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
        ) : error ? (
          <div className="px-6 py-8 text-sm text-red-600">{error}</div>
        ) : movements.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-12 text-center">
            <Package className="h-12 w-12 text-gray-300" />
            <h3 className="mt-4 text-lg font-semibold text-gray-900">No se encontraron movimientos</h3>
            <p className="mt-2 text-sm text-gray-500">
              Ajusta los filtros o intenta otra busqueda.
            </p>
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[1000px]">
                <thead className="bg-gray-50 text-left text-xs font-semibold uppercase tracking-wide text-gray-600">
                  <tr>
                    <th className="px-6 py-4">
                      <button
                        type="button"
                        onClick={() => toggleSort('date')}
                        className="inline-flex items-center gap-2 text-left text-xs font-semibold uppercase tracking-wide text-gray-600"
                      >
                        Fecha
                        <span className="text-[10px] text-gray-400">
                          {sortKey === 'date' ? (sortDir === 'asc' ? '▲' : '▼') : '↕'}
                        </span>
                      </button>
                    </th>
                    <th className="px-6 py-4">Codigo</th>
                    <th className="px-6 py-4">
                      <button
                        type="button"
                        onClick={() => toggleSort('type')}
                        className="inline-flex items-center gap-2 text-left text-xs font-semibold uppercase tracking-wide text-gray-600"
                      >
                        Tipo
                        <span className="text-[10px] text-gray-400">
                          {sortKey === 'type' ? (sortDir === 'asc' ? '▲' : '▼') : '↕'}
                        </span>
                      </button>
                    </th>
                    <th className="px-6 py-4">Producto</th>
                    <th className="px-6 py-4">
                      <button
                        type="button"
                        onClick={() => toggleSort('origin')}
                        className="inline-flex items-center gap-2 text-left text-xs font-semibold uppercase tracking-wide text-gray-600"
                      >
                        Origen
                        <span className="text-[10px] text-gray-400">
                          {sortKey === 'origin' ? (sortDir === 'asc' ? '▲' : '▼') : '↕'}
                        </span>
                      </button>
                    </th>
                    <th className="px-6 py-4">Destino</th>
                    <th className="px-6 py-4 text-right">
                      <button
                        type="button"
                        onClick={() => toggleSort('quantity')}
                        className="inline-flex items-center gap-2 text-right text-xs font-semibold uppercase tracking-wide text-gray-600"
                      >
                        Cantidad
                        <span className="text-[10px] text-gray-400">
                          {sortKey === 'quantity' ? (sortDir === 'asc' ? '▲' : '▼') : '↕'}
                        </span>
                      </button>
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200">
                  {movements.map(movement => (
                    <tr key={movement.id} className="text-sm text-gray-700">
                      <td className="px-6 py-4">{formatMovementDate(movement.creation_date)}</td>
                      <td className="px-6 py-4">{movement.movement_code || '-'}</td>
                      <td className="px-6 py-4">
                        {movement.movement_type_display || getMovementLabel(movement.movement_type)}
                      </td>
                      <td className="px-6 py-4">
                        {movement.product_name || movement.product_barcode || '-'}
                      </td>
                      <td className="px-6 py-4">{movement.from_location_name || '-'}</td>
                      <td className="px-6 py-4">{movement.to_location_name || '-'}</td>
                      <td className="px-6 py-4 text-right">{movement.quantity ?? '-'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Pagination */}
            {totalPages > 1 && (
              <div className="flex items-center justify-between border-t border-gray-200 px-6 py-4">
                <div className="text-sm text-gray-600">
                  Mostrando{' '}
                  <span className="font-semibold">{(currentPage - 1) * PAGE_SIZE + 1}</span> a{' '}
                  <span className="font-semibold">
                    {Math.min(currentPage * PAGE_SIZE, totalCount)}
                  </span>{' '}
                  de <span className="font-semibold">{totalCount}</span> movimientos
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
                    Pagina {currentPage} de {totalPages}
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
      </div>
    </div>
  );
};

export default AdminInventoryMovementsPage;
