// src/features/products/components/ProductCard.tsx

import React, { useState } from 'react';
import type { Product } from '../../../shared/types/product.types';
import { getProductImageUrl } from '../../../shared/utils/url.utils';
import { useAuth } from '../../../shared/stores';
import { useLocation } from 'react-router-dom';

interface ProductCardProps {
  product: Product;
  onAddToCart?: (
    product: Product,
    options?: { customPrice?: number; priceType?: 'retail' | 'wholesale' }
  ) => void;
  onViewDetails?: (product: Product) => void;
  onEdit?: (product: Product) => void;
  showActions?: boolean;
  className?: string;
  cartButtonSize?: 'sm' | 'md';
}

export const ProductCard: React.FC<ProductCardProps> = ({
  product,
  onAddToCart,
  onViewDetails,
  onEdit,
  showActions = true,
  className = '',
  cartButtonSize = 'md'
}) => {
  const { user } = useAuth();
  const location = useLocation();
  const isSellerTatView = location.pathname.includes('/seller-tat');
  const role = user?.profile?.role;
  const isSellerTat = role === 'seller_tt' || isSellerTatView;
  const isSellerExecutive = role === 'seller_executive';
  const showOnlyRetail = isSellerTat;
  const [imageLoading, setImageLoading] = useState(true);
  const [imageError, setImageError] = useState(false);

  // Obtener URL completa de la imagen del producto
  const productImageUrl = getProductImageUrl(product);

  const retailPrice = Number(product.retail_price) || 0;
  const wholesalePrice = Number((product as any).wholesale_price ?? 0) || 0;
  const [priceType, setPriceType] = useState<'retail' | 'wholesale'>(
    showOnlyRetail ? 'retail' : 'retail'
  );
  const [customRetail, setCustomRetail] = useState(retailPrice);
  const [customWholesale, setCustomWholesale] = useState(wholesalePrice);
  
  React.useEffect(() => {
    setPriceType(showOnlyRetail ? 'retail' : 'retail');
  }, [showOnlyRetail]);

  React.useEffect(() => {
    setCustomRetail(retailPrice);
    setCustomWholesale(wholesalePrice);
  }, [retailPrice, wholesalePrice, product?.bar_code]);

  // Formatear precio
  const formatPrice = (price: number) => {
    return new Intl.NumberFormat('es-CO', {
      style: 'currency',
      currency: 'COP',
      minimumFractionDigits: 0,
    }).format(price);
  };

  // Determinar color del stock
  const getStockColor = () => {
    if (product.total_stock <= 0 || !product.in_stock) return 'text-red-600 bg-red-50';
    if (product.needs_restock) return 'text-yellow-600 bg-yellow-50';
    return 'text-green-600 bg-green-50';
  };

  const handleImageLoad = () => {
    setImageLoading(false);
  };

  const handleImageError = () => {
    setImageLoading(false);
    setImageError(true);
  };

  const displayPrice =
    showOnlyRetail
      ? (isSellerExecutive ? customRetail : retailPrice)
      : priceType === 'wholesale'
        ? (isSellerExecutive ? customWholesale : wholesalePrice)
        : (isSellerExecutive ? customRetail : retailPrice);
  const showRetailComparison =
    Boolean(product.retail_price && product.retail_price > displayPrice && !isSellerTatView && !showOnlyRetail);

  return (
    <div 
      className={`bg-white rounded-lg shadow-md hover:shadow-lg transition-shadow duration-300 overflow-hidden cursor-pointer ${className}`}
      onClick={() => onEdit?.(product)}
    >
      {/* Imagen del producto */}
      <div className="relative aspect-square bg-gray-100">
        {imageLoading && (
          <div className="absolute inset-0 flex items-center justify-center">
            <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
          </div>
        )}
        
        <img
          src={imageError ? '/placeholder-product.svg' : productImageUrl}
          alt={product.name}
          className={`w-full h-full object-cover transition-opacity duration-300 ${
            imageLoading ? 'opacity-0' : 'opacity-100'
          }`}
          onLoad={handleImageLoad}
          onError={handleImageError}
        />

        {/* Badge de descuento
        {discountPercentage && (
          <div className="absolute top-2 left-2 bg-red-500 text-white px-2 py-1 rounded-md text-sm font-semibold">
            -{discountPercentage}%
          </div>
        )} 
         */}

        {/* Badge de estado */}
        <div className={`absolute top-2 right-2 px-2 py-1 rounded-md text-xs font-medium ${
          product.active ? 'bg-green-100 text-green-800' : 'bg-gray-100 text-gray-800'
        }`}>
          {product.active ? 'Activo' : 'Inactivo'}
        </div>
      </div>

      {/* Contenido de la tarjeta */}
      <div className="p-4">
        {/* Código del producto */}
        <div className="text-xs text-gray-500 mb-1">
          SKU: {product.bar_code}
        </div>

        {/* Nombre del producto */}
        <h3 className="font-semibold text-gray-900 mb-2 line-clamp-2">
          {product.name}
        </h3>

        {/* Descripción */}
        {product.description && (
          <p className="text-sm text-gray-600 mb-3 line-clamp-2">
            {product.description}
          </p>
        )}

        {/* Categoría */}
        {product.category_name && (
          <div className="text-xs text-blue-600 bg-blue-50 px-2 py-1 rounded-md inline-block mb-3">
            {product.category_name}
          </div>
        )}

        {/* Precios */}
        <div className="mb-3 space-y-3">
          <div className="flex items-center space-x-2">
            <span className="text-lg font-bold text-gray-900">
              {formatPrice(displayPrice)}
            </span>
            {showRetailComparison && (
              <span className="text-sm text-gray-500 line-through">
                {formatPrice(product.retail_price)}
              </span>
            )}
          </div>

          {showOnlyRetail ? null :
            ((isSellerTat || isSellerExecutive) && (
              <div className="space-y-2">
                <div className="flex flex-wrap items-center gap-2 text-xs text-gray-600">
                  <span className="font-medium text-gray-700">Precio:</span>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      setPriceType('retail');
                    }}
                    className={`rounded-full border px-2 py-1 ${
                      priceType === 'retail'
                        ? 'border-blue-600 bg-blue-50 text-blue-700'
                        : 'border-gray-200 text-gray-600 hover:border-gray-300'
                    }`}
                  >
                    Detal
                  </button>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      setPriceType('wholesale');
                    }}
                    className={`rounded-full border px-2 py-1 ${
                      priceType === 'wholesale'
                        ? 'border-blue-600 bg-blue-50 text-blue-700'
                        : 'border-gray-200 text-gray-600 hover:border-gray-300'
                    }`}
                  >
                    Distribuidor
                  </button>
                </div>

                {isSellerExecutive ? (
                  <div className="grid grid-cols-2 gap-2 text-xs">
                    <label className="flex flex-col gap-1">
                      <span className="text-gray-600">Detal</span>
                      <input
                        type="number"
                        min="0"
                        value={Number.isNaN(customRetail) ? '' : customRetail}
                        onChange={(e) => {
                          const value = Number(e.target.value);
                          setCustomRetail(Number.isNaN(value) ? 0 : value);
                        }}
                        onClick={(e) => e.stopPropagation()}
                        className="w-full rounded-md border border-gray-200 px-2 py-1 text-gray-900 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                      />
                    </label>
                    <label className="flex flex-col gap-1">
                      <span className="text-gray-600">Distribuidor</span>
                      <input
                        type="number"
                        min="0"
                        value={Number.isNaN(customWholesale) ? '' : customWholesale}
                        onChange={(e) => {
                          const value = Number(e.target.value);
                          setCustomWholesale(Number.isNaN(value) ? 0 : value);
                        }}
                        onClick={(e) => e.stopPropagation()}
                        className="w-full rounded-md border border-gray-200 px-2 py-1 text-gray-900 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                      />
                    </label>
                  </div>
                ) : (
                  <div className="grid grid-cols-2 gap-2 text-xs text-gray-600">
                    <div
                      className={`rounded-md border px-2 py-2 ${
                        priceType === 'retail'
                          ? 'border-blue-500 bg-blue-50'
                          : 'border-gray-200'
                      }`}
                    >
                      <div className="text-gray-500">Detal</div>
                      <div className="font-semibold text-gray-900">
                        {formatPrice(retailPrice)}
                      </div>
                    </div>
                    <div
                      className={`rounded-md border px-2 py-2 ${
                        priceType === 'wholesale'
                          ? 'border-blue-500 bg-blue-50'
                          : 'border-gray-200'
                      }`}
                    >
                      <div className="text-gray-500">Distribuidor</div>
                      <div className="font-semibold text-gray-900">
                        {formatPrice(wholesalePrice)}
                      </div>
                    </div>
                  </div>
                )}
              </div>
            ))}
        </div>

        {/* Stock */}
        <div className={`inline-flex items-center px-2 py-1 rounded-full text-xs font-medium mb-3 ${getStockColor()}`}>
          <div className="w-2 h-2 rounded-full bg-current mr-1"></div>
          Stock: {product.total_stock} unidades
        </div>

        {/* Acciones */}
        {showActions && (
          <div className="flex space-x-2">
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onViewDetails?.(product);
              }}
              className="flex-1 bg-gray-100 hover:bg-gray-200 text-gray-800 py-2 px-3 rounded-md text-sm font-medium transition-colors duration-200"
            >
              Ver detalles
            </button>
            {product.active && product.in_stock && product.total_stock > 0 && (
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  const options = isSellerExecutive
                    ? { customPrice: displayPrice, priceType }
                    : (isSellerTat ? { priceType } : undefined);
                  onAddToCart?.(product, options);
                }}
                className={`flex-1 bg-blue-600 hover:bg-blue-700 text-white rounded-md font-medium transition-colors duration-200 ${
                  cartButtonSize === 'sm'
                    ? 'py-1 px-2 text-xs'
                    : 'py-2 px-3 text-sm'
                }`}
              >
                Agregar
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

export default ProductCard;
