import React, { useEffect, useRef, useState } from 'react';
import {
  ArrowDownCircle,
  ArrowUpCircle,
  Package,
  Warehouse,
  X,
  MapPin
} from 'lucide-react';
import { inventoryService } from '../../../features/products/services/inventoryService';
import { productService } from '../../../features/products/services/productService';

export type MovementType = 'entry' | 'exit' | 'adjustment' | 'transfer';

export interface InventoryItem {
  id: number;
  product_code: string;
  product_name: string;
  warehouse_code: string;
  warehouse_name: string;
  current_stock: number;
  minimum_stock: number;
  maximum_stock: number;
  flooor?: string;
  aisle?: string;
  shelf?: string;
  bin?: string;
  columnn?: string;
  needs_restock?: boolean;
  overstock?: boolean;
  update_date?: string;
}

export interface Location {
  id: number;
  code: string;
  name: string;
}

interface Product {
  id: number;
  bar_code: string;
  name: string;
  retail_price: number;
}

const COLORS = {
  primary: 'bg-blue-600 hover:bg-blue-700 text-white',
  secondary: 'bg-gray-600 hover:bg-gray-700 text-white'
};

interface MovementModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: () => void;
  onNotify?: (type: 'success' | 'error', message: string) => void;
  type: MovementType;
  item?: InventoryItem | null;
  locations: Location[];
}

export const MovementModal: React.FC<MovementModalProps> = ({
  isOpen,
  onClose,
  onSuccess,
  onNotify,
  type,
  item,
  locations
}) => {
  const [formData, setFormData] = useState({
    product_barcode: '',
    quantity: 0,
    from_location_code: '',
    to_location_code: '',
    notes: '',
    flooor: '',
    aisle: '',
    shelf: '',
    bin: '',
    columnn: ''
  });
  const [loading, setLoading] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [productSearch, setProductSearch] = useState('');
  const [showProductDropdown, setShowProductDropdown] = useState(false);
  const [productOptions, setProductOptions] = useState<Product[]>([]);
  const searchTimer = useRef<number | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    if (item) {
      setFormData({
        product_barcode: item.product_code,
        quantity: 0,
        from_location_code: item.warehouse_code,
        to_location_code: '',
        notes: '',
        flooor: item.flooor || '',
        aisle: item.aisle || '',
        shelf: item.shelf || '',
        bin: item.bin || '',
        columnn: item.columnn || ''
      });
      setProductSearch(item.product_name);
    } else {
      setFormData({
        product_barcode: '',
        quantity: 0,
        from_location_code: '',
        to_location_code: '',
        notes: '',
        flooor: '',
        aisle: '',
        shelf: '',
        bin: '',
        columnn: ''
      });
      setProductSearch('');
    }
    setErrors({});
    setLoading(false);
    setShowProductDropdown(false);
  }, [isOpen, item]);

  useEffect(() => {
    if (searchTimer.current) {
      window.clearTimeout(searchTimer.current);
    }
    const term = productSearch.trim();
    if (term.length < 2) {
      setProductOptions([]);
      return;
    }
    searchTimer.current = window.setTimeout(async () => {
      try {
        const results = await productService.searchProducts(term, 10);
        setProductOptions(results);
      } catch (err) {
        console.error('Error al buscar productos:', err);
        setProductOptions([]);
      }
    }, 300);
    return () => {
      if (searchTimer.current) {
        window.clearTimeout(searchTimer.current);
      }
    };
  }, [productSearch]);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      const target = event.target as HTMLElement;
      if (!target.closest('.product-search-container')) {
        setShowProductDropdown(false);
      }
    };
    if (showProductDropdown) {
      document.addEventListener('mousedown', handleClickOutside);
      return () => document.removeEventListener('mousedown', handleClickOutside);
    }
  }, [showProductDropdown]);

  const filteredProducts = productOptions
    .filter(
      product =>
        product.name.toLowerCase().includes(productSearch.toLowerCase()) ||
        product.bar_code.toLowerCase().includes(productSearch.toLowerCase())
    )
    .slice(0, 10);

  const handleProductSelect = (product: Product) => {
    setFormData(form => ({ ...form, product_barcode: product.bar_code }));
    setProductSearch(`${product.name} - ${product.bar_code}`);
    setShowProductDropdown(false);
  };

  const getTitle = () => {
    switch (type) {
      case 'entry':
        return 'Entrada de Inventario';
      case 'exit':
        return 'Salida de Inventario';
      case 'adjustment':
        return 'Ajuste de Inventario';
      case 'transfer':
        return 'Transferencia de Inventario';
      default:
        return 'Movimiento de Inventario';
    }
  };

  const getIcon = () => {
    switch (type) {
      case 'entry':
        return <ArrowDownCircle className="h-6 w-6 text-green-600" />;
      case 'exit':
        return <ArrowUpCircle className="h-6 w-6 text-red-600" />;
      case 'adjustment':
        return <Package className="h-6 w-6 text-blue-600" />;
      case 'transfer':
        return <Warehouse className="h-6 w-6 text-purple-600" />;
      default:
        return <Package className="h-6 w-6 text-gray-600" />;
    }
  };

  const validateForm = () => {
    const newErrors: Record<string, string> = {};
    if (!formData.product_barcode.trim()) {
      newErrors.product_barcode = 'Seleccione un producto';
    }
    if (!formData.quantity || formData.quantity <= 0) {
      newErrors.quantity = 'La cantidad debe ser mayor a 0';
    }
    if (type !== 'entry' && !formData.from_location_code.trim()) {
      newErrors.from_location_code = 'Seleccione una ubicación de origen';
    }
    if ((type === 'entry' || type === 'transfer') && !formData.to_location_code.trim()) {
      newErrors.to_location_code = 'Seleccione una ubicación de destino';
    }
    if (
      type === 'transfer' &&
      formData.from_location_code &&
      formData.to_location_code &&
      formData.from_location_code === formData.to_location_code
    ) {
      newErrors.to_location_code = 'La ubicación de destino debe ser diferente al origen';
    }
    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!validateForm()) return;
    setLoading(true);
    setErrors({});
    try {
      const movementPayload: any = {
        movement_type: type,
        product_barcode: formData.product_barcode.trim(),
        quantity: Number(formData.quantity)
      };
      if (formData.notes.trim()) {
        movementPayload.notes = formData.notes.trim();
      }
      if (type === 'entry') {
        if (!formData.to_location_code.trim()) {
          throw new Error('Debe seleccionar una ubicación de destino para entradas');
        }
        movementPayload.to_location_code = formData.to_location_code.trim();
        ['flooor', 'aisle', 'shelf', 'bin', 'columnn'].forEach(key => {
          const value = (formData as any)[key];
          if (value && value.trim()) {
            movementPayload[key] = value.trim();
          }
        });
      } else if (type === 'exit' || type === 'adjustment') {
        if (!formData.from_location_code.trim()) {
          throw new Error('Debe seleccionar una ubicación de origen para este movimiento');
        }
        movementPayload.from_location_code = formData.from_location_code.trim();
      } else if (type === 'transfer') {
        if (!formData.from_location_code.trim() || !formData.to_location_code.trim()) {
          throw new Error('Debe seleccionar ubicaciones de origen y destino para transferencias');
        }
        movementPayload.from_location_code = formData.from_location_code.trim();
        movementPayload.to_location_code = formData.to_location_code.trim();
        ['flooor', 'aisle', 'shelf', 'bin', 'columnn'].forEach(key => {
          const value = (formData as any)[key];
          if (value && value.trim()) {
            movementPayload[key] = value.trim();
          }
        });
      }
      await inventoryService.createMovement(movementPayload);
      setLoading(false);
      onClose();
      await new Promise(resolve => setTimeout(resolve, 300));
      onSuccess();
    } catch (error) {
      console.error('Error al crear movimiento:', error);
      let errorMessage = 'Error al procesar el movimiento. Intente nuevamente.';
      if (error instanceof Error) {
        errorMessage = error.message;
      }
      setErrors({ general: errorMessage });
      onNotify?.('error', errorMessage);
    } finally {
      setLoading(false);
    }
  };

  if (!isOpen) return null;

  const showLocationFields = type === 'entry' || type === 'transfer';

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
      <div className="w-full max-w-2xl max-h-[90vh] flex flex-col rounded-2xl bg-white shadow-2xl overflow-hidden">
        {/* Header - Fijo */}
        <div className="flex-shrink-0 flex items-center justify-between border-b border-gray-200 px-6 py-4 bg-white">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-blue-100">
              {getIcon()}
            </div>
            <div>
              <h2 className="text-lg font-semibold text-gray-900">{getTitle()}</h2>
              {item && <p className="text-sm text-gray-500">{item.product_name}</p>}
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-2 text-gray-400 transition-colors hover:bg-gray-100 hover:text-gray-600"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Contenido del formulario - Con scroll */}
        <div className="flex-1 overflow-y-auto px-6 py-4">
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="product-search-container relative">
              <label className="mb-2 block text-sm font-medium text-gray-700">
                Producto <span className="text-red-500">*</span>
              </label>
              <input
                type="text"
                value={productSearch}
                onChange={e => {
                  setProductSearch(e.target.value);
                  if (!showProductDropdown) {
                    setShowProductDropdown(true);
                  }
                }}
                disabled={!!item || loading}
                className={`w-full rounded-lg border px-3 py-2 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 ${
                  errors.product_barcode ? 'border-red-300 bg-red-50' : 'border-gray-300'
                } ${item ? 'bg-gray-100' : ''}`}
                placeholder="Buscar por nombre o código"
              />
              {errors.product_barcode && (
                <p className="mt-1 text-xs text-red-500">{errors.product_barcode}</p>
              )}
              {!item && (
                <p className="mt-1 text-xs text-gray-500">
                  💡 Escribe el código de barras o nombre del producto
                </p>
              )}
              {showProductDropdown && !item && productSearch && filteredProducts.length > 0 && (
                <div className="absolute z-10 mt-1 max-h-60 w-full overflow-auto rounded-lg border border-gray-300 bg-white shadow-lg">
                  {filteredProducts.map(product => (
                    <button
                      key={product.bar_code}
                      type="button"
                      onClick={() => handleProductSelect(product)}
                      className="w-full border-b border-gray-100 px-4 py-3 text-left transition-colors hover:bg-blue-50 last:border-b-0"
                    >
                      <div className="font-medium text-gray-900">{product.name}</div>
                      <div className="text-xs text-gray-500">Código: {product.bar_code}</div>
                    </button>
                  ))}
                </div>
              )}
            </div>

            <div>
              <label className="mb-2 block text-sm font-medium text-gray-700">
                Cantidad <span className="text-red-500">*</span>
              </label>
              <input
                type="number"
                min="1"
                value={formData.quantity || ''}
                onChange={e => setFormData({ ...formData, quantity: Number(e.target.value) })}
                disabled={loading}
                className={`w-full rounded-lg border px-3 py-2 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 ${
                  errors.quantity ? 'border-red-300 bg-red-50' : 'border-gray-300'
                }`}
                placeholder="Ingrese la cantidad"
              />
              {errors.quantity && <p className="mt-1 text-xs text-red-500">{errors.quantity}</p>}
              {item && (
                <p className="mt-1 text-xs text-gray-500">
                  Stock actual: <span className="font-semibold">{item.current_stock}</span> unidades
                </p>
              )}
            </div>

            {type !== 'entry' && (
              <div>
                <label className="mb-2 block text-sm font-medium text-gray-700">
                  Ubicación de origen <span className="text-red-500">*</span>
                </label>
                <select
                  value={formData.from_location_code}
                  onChange={e => setFormData({ ...formData, from_location_code: e.target.value })}
                  disabled={!!item || loading}
                  className={`w-full rounded-lg border px-3 py-2 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 ${
                    errors.from_location_code ? 'border-red-300 bg-red-50' : 'border-gray-300'
                  } ${item ? 'bg-gray-100' : ''}`}
                >
                  <option value="">Seleccione una ubicación</option>
                  {locations.map(location => (
                    <option key={location.code} value={location.code}>
                      {location.name} ({location.code})
                    </option>
                  ))}
                </select>
                {errors.from_location_code && (
                  <p className="mt-1 text-xs text-red-500">{errors.from_location_code}</p>
                )}
              </div>
            )}

            {(type === 'entry' || type === 'transfer') && (
              <div>
                <label className="mb-2 block text-sm font-medium text-gray-700">
                  Ubicación de destino <span className="text-red-500">*</span>
                </label>
                <select
                  value={formData.to_location_code}
                  onChange={e => setFormData({ ...formData, to_location_code: e.target.value })}
                  disabled={loading}
                  className={`w-full rounded-lg border px-3 py-2 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 ${
                    errors.to_location_code ? 'border-red-300 bg-red-50' : 'border-gray-300'
                  }`}
                >
                  <option value="">Seleccione una ubicación</option>
                  {locations.map(location => (
                    <option key={location.code} value={location.code}>
                      {location.name} ({location.code})
                    </option>
                  ))}
                </select>
                {errors.to_location_code && (
                  <p className="mt-1 text-xs text-red-500">{errors.to_location_code}</p>
                )}
              </div>
            )}

            {showLocationFields && (
              <div className="rounded-lg border border-gray-200 bg-gray-50 p-4">
                <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-gray-700">
                  <MapPin className="h-4 w-4" />
                  Detalles de ubicación (opcional)
                </h3>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-gray-600">Piso o escalera</label>
                    <input
                      type="text"
                      value={formData.flooor}
                      onChange={e => setFormData({ ...formData, flooor: e.target.value.toUpperCase() })}
                      disabled={loading}
                      className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                      placeholder="P1"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-gray-600">Pasillo</label>
                    <input
                      type="text"
                      value={formData.aisle}
                      onChange={e => setFormData({ ...formData, aisle: e.target.value.toUpperCase() })}
                      disabled={loading}
                      className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                      placeholder="A1"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-gray-600">Estante</label>
                    <input
                      type="text"
                      value={formData.shelf}
                      onChange={e => setFormData({ ...formData, shelf: e.target.value.toUpperCase() })}
                      disabled={loading}
                      className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                      placeholder="E2"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-gray-600">Fila</label>
                    <input
                      type="text"
                      value={formData.bin}
                      onChange={e => setFormData({ ...formData, bin: e.target.value.toUpperCase() })}
                      disabled={loading}
                      className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                      placeholder="F3"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-gray-600">Columna</label>
                    <input
                      type="text"
                      value={formData.columnn}
                      onChange={e => setFormData({ ...formData, columnn: e.target.value.toUpperCase() })}
                      disabled={loading}
                      className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                      placeholder="C4"
                    />
                  </div>
                </div>
              </div>
            )}

            <div>
              <label className="mb-2 block text-sm font-medium text-gray-700">Notas</label>
              <textarea
                value={formData.notes}
                onChange={e => setFormData({ ...formData, notes: e.target.value })}
                disabled={loading}
                rows={3}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                placeholder="Observaciones adicionales..."
              />
            </div>
          </form>
        </div>

        {/* Footer - Fijo */}
        <div className="flex-shrink-0 border-t border-gray-200 px-6 py-4 bg-white">
          <div className="flex flex-col gap-3 sm:flex-row sm:justify-end">
            <button
              type="button"
              onClick={onClose}
              disabled={loading}
              className={`rounded-lg px-4 py-2 text-sm font-medium transition-colors ${COLORS.secondary} disabled:opacity-50 w-full sm:w-auto`}
            >
              Cancelar
            </button>
            <button
              type="button"
              onClick={handleSubmit}
              disabled={loading}
              className={`inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition-colors ${COLORS.primary} disabled:opacity-50 w-full sm:w-auto`}
            >
              {loading && <Package className="h-4 w-4 animate-spin" />}
              {loading ? 'Procesando...' : 'Confirmar Movimiento'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};