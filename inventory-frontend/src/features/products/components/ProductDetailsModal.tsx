// src/features/products/components/ProductDetailsModal.tsx
import React from 'react';
import { Package, Barcode, Layers, Boxes, Tag } from 'lucide-react';
import type { Product } from '../../../shared/types/product.types';
import { Modal } from '../../../shared/components';
import { getProductImageUrl } from '../../../shared/utils/url.utils';

interface ProductDetailsModalProps {
  isOpen: boolean;
  product: Product | null;
  onClose: () => void;
  showWholesale?: boolean;
}

const ProductDetailsModal: React.FC<ProductDetailsModalProps> = ({
  isOpen,
  product,
  onClose,
  showWholesale = true,
}) => {
  if (!product) return null;

  const imageUrl = getProductImageUrl(product);
  const retailPrice = Number(product.retail_price) || 0;
  const wholesalePrice = Number((product as any).wholesale_price ?? 0) || 0;
  const locationCount = product.stock_by_location
    ? Object.keys(product.stock_by_location).length
    : 0;

  const formatPrice = (price: number) =>
    new Intl.NumberFormat('es-CO', {
      style: 'currency',
      currency: 'COP',
      minimumFractionDigits: 0,
    }).format(price);

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Detalles del producto"
      description={product.bar_code}
      size="xl"
    >
      <div className="max-h-[80vh] overflow-y-auto pr-1">
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-gray-200 bg-gray-50 p-4">
          <div className="aspect-square overflow-hidden rounded-xl bg-white shadow-sm">
            <img
              src={imageUrl || '/placeholder-product.svg'}
              alt={product.name}
              className="h-full w-full object-cover"
              onError={(event) => {
                event.currentTarget.src = '/placeholder-product.svg';
              }}
            />
          </div>
          <div className="mt-4 flex flex-wrap gap-2 text-xs text-gray-600">
            <span className="inline-flex items-center gap-1 rounded-full bg-white px-3 py-1 shadow-sm">
              <Barcode className="h-3 w-3" />
              SKU: {product.bar_code}
            </span>
            <span className="inline-flex items-center gap-1 rounded-full bg-white px-3 py-1 shadow-sm">
              <Layers className="h-3 w-3" />
              {product.category_name || 'Sin categoría'}
            </span>
          </div>
        </div>

        <div className="flex flex-col gap-4">
          <div>
            <h2 className="text-2xl font-semibold text-gray-900">{product.name}</h2>
            {product.description && (
              <p className="mt-2 text-sm text-gray-600">{product.description}</p>
            )}
          </div>

          <div className="grid grid-cols-1 gap-3">
            <div className="rounded-xl border border-blue-100 bg-blue-50/60 p-4">
              <p className="text-xs font-semibold text-blue-700">Precio detal</p>
              <p className="mt-2 text-xl font-semibold text-blue-900">
                {formatPrice(retailPrice)}
              </p>
            </div>
            {showWholesale && (
              <div className="rounded-xl border border-amber-100 bg-amber-50/60 p-4">
                <p className="text-xs font-semibold text-amber-700">Precio distribuidor</p>
                <p className="mt-2 text-xl font-semibold text-amber-900">
                  {formatPrice(wholesalePrice)}
                </p>
              </div>
            )}
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div className="flex items-center gap-3 rounded-xl border border-gray-200 bg-white p-4">
              <Boxes className="h-5 w-5 text-gray-500" />
              <div>
                <p className="text-xs text-gray-500">Stock total</p>
                <p className="text-base font-semibold text-gray-900">
                  {product.total_stock ?? 0} unidades
                </p>
              </div>
            </div>
            <div className="flex items-center gap-3 rounded-xl border border-gray-200 bg-white p-4">
              <Tag className="h-5 w-5 text-gray-500" />
              <div>
                <p className="text-xs text-gray-500">Estado</p>
                <p className="text-base font-semibold text-gray-900">
                  {product.active ? 'Activo' : 'Inactivo'}
                </p>
              </div>
            </div>
          </div>

            <div className="rounded-xl border border-gray-200 bg-white p-4">
              <div className="flex items-center gap-2 text-sm font-semibold text-gray-700">
                <Package className="h-4 w-4 text-gray-500" />
                Ubicaciones
              </div>
              <p className="mt-2 text-sm text-gray-600">
                {locationCount > 0
                  ? `${locationCount} ubicaciones registradas`
                  : 'Sin ubicaciones registradas'}
              </p>
            </div>
          </div>
        </div>
      </div>
    </Modal>
  );
};

export default ProductDetailsModal;
