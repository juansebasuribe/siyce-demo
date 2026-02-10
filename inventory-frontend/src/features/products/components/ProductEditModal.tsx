import React, { useState, useEffect, useRef } from "react";
import { ApiClientError, ValidationError } from "../../../shared/services/api/apiClient";
import {
  X,
  Package,
  DollarSign,
  Upload,
  Trash2,
  Save,
} from "lucide-react";
import { productService } from "../services/productService";
import { categoryService } from "../services/categoryService";
import { providerService } from "../../../shared/services/providerService";
import { getProductImageUrl } from "../../../shared/utils/url.utils";
import type {
  Product,
  ProductUpdate,
  Provider,
} from "../../../shared/types/product.types";

interface Category {
  id: number;
  name: string;
  level: number;
  is_active: boolean;
}

interface ProductEditModalProps {
  isOpen: boolean;
  onClose: () => void;
  product: Product | null;
  onProductUpdated: (product: Product) => void;
}

export const ProductEditModal: React.FC<ProductEditModalProps> = ({
  isOpen,
  onClose,
  product,
  onProductUpdated,
}) => {
  const isMountedRef = useRef(true);

  useEffect(() => {
    isMountedRef.current = true;
    return () => {
      isMountedRef.current = false;
    };
  }, []);

  const [formData, setFormData] = useState({
    name: "",
    description: "",
    retail_price: 0,
    wholesale_price: 0,
    cost_price: 0,
    category: 1,
    provider: undefined as number | undefined,
  });

  const [categories, setCategories] = useState<Category[]>([]);
  const [providers, setProviders] = useState<Provider[]>([]);
  const [providersLoading, setProvidersLoading] = useState(false);
  const [loading, setLoading] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [currentMainImage, setCurrentMainImage] = useState("");
  const [mainImage, setMainImage] = useState<File | null>(null);
  const [mainImagePreview, setMainImagePreview] = useState("");
  const fileInputRef = React.useRef<HTMLInputElement | null>(null);

  const getValidationMessage = (details?: Record<string, unknown>): string | null => {
    if (!details) return null;

    const [firstKey] = Object.keys(details);
    if (!firstKey) return null;

    const value = details[firstKey];

    if (Array.isArray(value) && value.length > 0) {
      return `${firstKey}: ${String(value[0])}`;
    }

    if (typeof value === "string") {
      return `${firstKey}: ${value}`;
    }

    if (value && typeof value === "object") {
      return `${firstKey}: ${JSON.stringify(value)}`;
    }

    return JSON.stringify(details);
  };

  // Cargar categorías
  useEffect(() => {
    if (!isOpen) return;
    
    let isMounted = true;
    
    categoryService
      .getCategories()
      .then((data) => {
        if (isMounted && isMountedRef.current) {
          setCategories(data.results || []);
        }
      })
      .catch((error) => {
        if (isMounted && isMountedRef.current) {
          console.error("Error loading categories:", error);
        }
      });
      
    return () => {
      isMounted = false;
    };
  }, [isOpen]);

  useEffect(() => {
    if (!isOpen) return;
    let isMounted = true;
    const fetchProviders = async () => {
      try {
        setProvidersLoading(true);
        const response = await providerService.getProviders({ active: true, page_size: 100 });
        if (isMounted) {
          let nextProviders = response.results || [];
          const currentProviderId = product?.primary_provider?.id ?? product?.provider ?? undefined;
          if (currentProviderId && !nextProviders.some((p) => p.id === currentProviderId)) {
            if (product?.primary_provider) {
              nextProviders = [product.primary_provider, ...nextProviders];
            }
          }
          setProviders(nextProviders);
        }
      } catch (error) {
        console.error("Error loading providers:", error);
      } finally {
        if (isMounted) setProvidersLoading(false);
      }
    };
    fetchProviders();
    return () => {
      isMounted = false;
    };
  }, [isOpen, product?.id, product?.primary_provider?.id, product?.provider]);

  // Cargar datos del producto
  useEffect(() => {
    if (isOpen && product) {
      // Log para depuración
      console.log("[ProductEditModal] product recibido:", product);
      const providerId =
        product.primary_provider?.id ??
        product.provider ??
        product.provider_relationships?.find((rel) => rel.is_primary)?.provider;

      setFormData({
        name: product.name,
        description: product.description || "",
        retail_price: product.retail_price,
        // Igual que en ProductCard: siempre número, nunca undefined ni string
        wholesale_price: Number((product as any).wholesale_price ?? 0) || 0,
        cost_price: product.cost_price,
        category: product.category,
        provider: providerId,
      });

      if (product.main_image) {
        setCurrentMainImage(getProductImageUrl(product));
      }

      setMainImage(null);
      setMainImagePreview("");
      setErrors({});
    }
  }, [isOpen, product?.id]);

  useEffect(() => {
    if (!isOpen || !product) return;
    if (formData.provider !== undefined && formData.provider !== null) return;

    let isMounted = true;
    const fetchProductDetail = async () => {
      try {
        const detailed = await productService.getProductByBarCode(product.bar_code);
        if (!isMounted || !isMountedRef.current) return;

        const providerId =
          detailed.primary_provider?.id ??
          detailed.provider ??
          detailed.provider_relationships?.find((rel) => rel.is_primary)?.provider;

        if (providerId) {
          setFormData((prev) => ({
            ...prev,
            provider: prev.provider ?? providerId,
          }));
        }

        if (detailed.primary_provider?.id) {
          setProviders((prev) => {
            if (prev.some((p) => p.id === detailed.primary_provider?.id)) return prev;
            return detailed.primary_provider ? [detailed.primary_provider, ...prev] : prev;
          });
        }
      } catch (error) {
        console.error("Error loading product detail:", error);
      }
    };

    void fetchProductDetail();
    return () => {
      isMounted = false;
    };
  }, [isOpen, product?.bar_code, formData.provider]);

  const handleInputChange = (
    e: React.ChangeEvent<
      HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement
    >
  ) => {
    const { name, value, type } = e.target;
    const upperFields = new Set(['name']);

    setFormData((prev) => ({
      ...prev,
      [name]: type === "number"
        ? parseFloat(value) || 0
        : (upperFields.has(name) ? value.toUpperCase() : value),
    }));

    if (errors[name]) {
      setErrors((prev) => {
        const newErrors = { ...prev };
        delete newErrors[name];
        return newErrors;
      });
    }
  };

  const handleMainImageChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) {
      console.log("⚠️ No se seleccionó archivo");
      return;
    }

    console.log("📸 Archivo seleccionado:", {
      name: file.name,
      size: file.size,
      type: file.type
    });

    if (!file.type.startsWith("image/")) {
      console.error("❌ Tipo de archivo inválido:", file.type);
      setErrors((prev) => ({ ...prev, main_image: "Debe ser una imagen válida" }));
      return;
    }

    if (file.size > 5 * 1024 * 1024) {
      console.error("❌ Archivo muy grande:", file.size);
      setErrors((prev) => ({ ...prev, main_image: "Imagen debe ser menor a 5MB" }));
      return;
    }

    setMainImage(file);
    console.log("✅ Archivo guardado en estado mainImage");

    const reader = new FileReader();
    reader.onload = (e) => {
      setMainImagePreview(e.target?.result as string);
      console.log("✅ Preview creado exitosamente");
    };
    reader.onerror = (error) => {
      console.error("❌ Error al crear preview:", error);
    };
    reader.readAsDataURL(file);

    if (errors.main_image) {
      setErrors((prev) => {
        const newErrors = { ...prev };
        delete newErrors.main_image;
        return newErrors;
      });
    }
  };

  const removeMainImage = () => {
    setMainImage(null);
    setMainImagePreview("");
    if (fileInputRef.current) {
      try {
        fileInputRef.current.value = "";
      } catch (e) {
        // some older browsers may throw, but it's safe to ignore here
        console.warn('Could not reset file input value', e);
      }
    }
  };

  const validateForm = (): boolean => {
    const newErrors: Record<string, string> = {};

    if (!formData.name.trim()) {
      newErrors.name = "Nombre requerido";
    }

    if (formData.retail_price <= 0) {
      newErrors.retail_price = "Precio debe ser mayor a 0";
    }

    if (formData.wholesale_price <= 0) {
      newErrors.wholesale_price = "Precio al por mayor debe ser mayor a 0";
    }

    if (formData.cost_price <= 0) {
      newErrors.cost_price = "Costo debe ser mayor a 0";
    }

    if (formData.wholesale_price < formData.cost_price) {
      newErrors.wholesale_price = "Precio al por mayor debe ser mayor o igual al costo";
    }

    if (formData.retail_price < formData.wholesale_price) {
      newErrors.retail_price = "Precio de venta debe ser mayor o igual al por mayor";
    }

    if (formData.retail_price <= formData.cost_price) {
      newErrors.retail_price = "Precio debe ser mayor al costo";
    }

    if (!formData.category) {
      newErrors.category = "Categoría requerida";
    }
    if (!formData.provider) {
      newErrors.provider = "Proveedor requerido";
    }

    // NOTA: minimum_stock y maximum_stock se configuran en InventoryItem, no aquí

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleProviderChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const value = e.target.value ? Number(e.target.value) : undefined;
    setFormData((prev) => ({
      ...prev,
      provider: value,
    }));
    if (errors.provider) {
      setErrors((prev) => {
        const newErrors = { ...prev };
        delete newErrors.provider;
        return newErrors;
      });
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!validateForm() || !product) return;

    setLoading(true);

    try {
      const productData: ProductUpdate = {
        ...formData,
        main_image: mainImage || undefined,
      };

      console.log("📤 Datos de actualización:", {
        barCode: product.bar_code,
        hasMainImage: !!mainImage,
        mainImageInfo: mainImage ? {
          name: mainImage.name,
          size: mainImage.size,
          type: mainImage.type
        } : null,
        formFields: Object.keys(formData)
      });

      const updatedProduct = await productService.updateProduct(
        product.bar_code,
        productData
      );

      console.log("✅ Producto actualizado exitosamente");
      
      if (isMountedRef.current) {
        setLoading(false);
        // Notificar al padre ANTES de cerrar (para evitar conflictos DOM)
        onProductUpdated(updatedProduct);
        // Cerrar modal después de 200ms para dar tiempo a React
        setTimeout(() => {
          if (isMountedRef.current) {
            onClose();
          }
        }, 200);
      }
      
    } catch (error: unknown) {
      console.error("❌ Error al actualizar:", error);

      // Aplicar estado de error primero
      if (isMountedRef.current) {
        let errorMessage = "Error al actualizar el producto";

        if (error instanceof ValidationError) {
          console.error("📋 Validation details:", error.details);
          const detailsMessage = getValidationMessage(error.details);
          errorMessage = detailsMessage || error.message || errorMessage;
        } else if (error instanceof ApiClientError) {
          errorMessage = error.message || errorMessage;
        } else if (error instanceof Error) {
          errorMessage = error.message || errorMessage;
        }

        setErrors({ general: errorMessage });
        setLoading(false);
      }
    }
  };

  if (!isOpen || !product) {
    return null;
  }

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
      <div className="bg-white rounded-xl max-w-2xl w-full max-h-[90vh] overflow-y-auto">
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b border-gray-200 sticky top-0 bg-white z-10">
          <div>
            <h2 className="text-2xl font-bold text-gray-900">Editar Producto</h2>
            <p className="text-gray-600 text-sm mt-1">{product.bar_code}</p>
          </div>
          <button
            onClick={onClose}
            disabled={loading}
            className="p-2 hover:bg-gray-100 rounded-lg transition-colors disabled:opacity-50"
          >
            <X className="w-6 h-6" />
          </button>
        </div>

      {/* Form */}
      <form onSubmit={handleSubmit} className="p-6 space-y-6">
        {/* Error general */}
        {errors.general && (
          <div className="p-4 bg-red-50 border border-red-200 rounded-lg">
            <p className="text-red-600 text-sm font-medium">{errors.general}</p>
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Información básica */}
          <div className="space-y-4">
            <h3 className="text-lg font-semibold text-gray-900 flex items-center">
              <Package className="w-5 h-5 mr-2" />
              Información
            </h3>

            {/* Nombre */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Nombre del Producto *
              </label>
              <input
                type="text"
                name="name"
                value={formData.name}
                onChange={handleInputChange}
                className={`w-full px-3 py-2 border rounded-lg focus:ring-2 focus:ring-green-500 focus:border-transparent transition ${
                  errors.name ? "border-red-500" : "border-gray-300"
                }`}
                placeholder="Nombre del producto"
                disabled={loading}
              />
              {errors.name && (
                <p className="text-red-500 text-xs mt-1">{errors.name}</p>
              )}
            </div>

            {/* Descripción */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Descripción
              </label>
              <textarea
                name="description"
                value={formData.description}
                onChange={handleInputChange}
                rows={3}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-green-500 focus:border-transparent transition disabled:opacity-50"
                placeholder="Descripción del producto..."
                disabled={loading}
              />
            </div>

            {/* Categoría */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Categoría *
              </label>
              <select
                name="category"
                value={formData.category}
                onChange={handleInputChange}
                className={`w-full px-3 py-2 border rounded-lg focus:ring-2 focus:ring-green-500 focus:border-transparent transition ${
                  errors.category ? "border-red-500" : "border-gray-300"
                }`}
                disabled={loading}
              >
                <option value="">Seleccionar categoría</option>
                {categories.map((cat) => (
                  <option key={cat.id} value={cat.id}>
                    {cat.name}
                  </option>
                ))}
              </select>
              {errors.category && (
                <p className="text-red-500 text-xs mt-1">{errors.category}</p>
              )}
            </div>

            {/* Proveedor */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Proveedor *
              </label>
              <select
                name="provider"
                value={formData.provider ?? ""}
                onChange={handleProviderChange}
                className={`w-full px-3 py-2 border rounded-lg focus:ring-2 focus:ring-green-500 focus:border-transparent transition ${
                  errors.provider ? "border-red-500" : "border-gray-300"
                }`}
                required
                disabled={loading || providersLoading}
              >
                <option value="">
                  {providersLoading
                    ? "Cargando proveedores..."
                    : "Seleccionar proveedor"}
                </option>
                {providers.map((provider) => (
                  <option key={provider.id} value={provider.id}>
                    {provider.name}
                  </option>
                ))}
              </select>
              {errors.provider && (
                <p className="text-red-500 text-xs mt-1">{errors.provider}</p>
              )}
              {!providersLoading && providers.length === 0 && (
                <p className="text-xs text-amber-600 mt-1">
                  No hay proveedores activos disponibles. Registra uno antes de
                  guardar.
                </p>
              )}
            </div>
          </div>

          {/* Precios e imagen */}
          <div className="space-y-4">
            <h3 className="text-lg font-semibold text-gray-900 flex items-center">
              <DollarSign className="w-5 h-5 mr-2" />
              Precios e Imágen
            </h3>

            {/* Precio de costo */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Precio Costo *
              </label>
              <input
                type="number"
                name="cost_price"
                value={formData.cost_price}
                onChange={handleInputChange}
                min="0"
                step="0.01"
                className={`w-full px-3 py-2 border rounded-lg focus:ring-2 focus:ring-green-500 focus:border-transparent transition ${
                  errors.cost_price ? "border-red-500" : "border-gray-300"
                }`}
                placeholder="0.00"
                disabled={loading}
              />
              {errors.cost_price && (
                <p className="text-red-500 text-xs mt-1">{errors.cost_price}</p>
              )}
            </div>

            {/* Precio al por mayor */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Precio distribuidor *
              </label>
              <input
                type="number"
                name="wholesale_price"
                value={formData.wholesale_price}
                onChange={handleInputChange}
                min="0"
                step="0.01"
                className={`w-full px-3 py-2 border rounded-lg focus:ring-2 focus:ring-green-500 focus:border-transparent transition ${
                  errors.wholesale_price ? "border-red-500" : "border-gray-300"
                }`}
                placeholder="0.00"
                disabled={loading}
              />
              {errors.wholesale_price && (
                <p className="text-red-500 text-xs mt-1">{errors.wholesale_price}</p>
              )}
            </div>

            

            {/* Precio de venta */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Precio de Venta *
              </label>
              <input
                type="number"
                name="retail_price"
                value={formData.retail_price}
                onChange={handleInputChange}
                min="0"
                step="0.01"
                className={`w-full px-3 py-2 border rounded-lg focus:ring-2 focus:ring-green-500 focus:border-transparent transition ${
                  errors.retail_price ? "border-red-500" : "border-gray-300"
                }`}
                placeholder="0.00"
                disabled={loading}
              />
              {errors.retail_price && (
                <p className="text-red-500 text-xs mt-1">{errors.retail_price}</p>
              )}
            </div>

            {/* Imagen principal */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Imagen Principal
              </label>

              {currentMainImage && !mainImagePreview && (
                <div className="mb-3">
                  <img
                    src={currentMainImage}
                    alt="Imagen actual"
                    className="w-32 h-32 object-cover rounded-lg border border-gray-300"
                  />
                </div>
              )}

              {mainImagePreview && (
                <div className="mb-3">
                  <img
                    src={mainImagePreview}
                    alt="Nueva imagen"
                    className="w-32 h-32 object-cover rounded-lg border-2 border-green-500"
                  />
                </div>
              )}

              <div className="flex gap-2">
                <label className="flex-1 px-3 py-2 border-2 border-dashed border-gray-300 rounded-lg cursor-pointer hover:border-green-500 transition text-center disabled:opacity-50">
                  <Upload className="w-4 h-4 inline mr-2" />
                  <span className="text-sm">Cambiar imagen</span>
                  <input
                    type="file"
                    id="main-image-input"
                    ref={fileInputRef}
                    accept="image/*"
                    onChange={handleMainImageChange}
                    className="hidden"
                    disabled={loading}
                  />
                </label>

                {mainImage && (
                  <button
                    type="button"
                    onClick={removeMainImage}
                    className="px-3 py-2 bg-red-50 text-red-600 rounded-lg hover:bg-red-100 transition disabled:opacity-50"
                    disabled={loading}
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                )}
              </div>

              {errors.main_image && (
                <p className="text-red-500 text-xs mt-2">{errors.main_image}</p>
              )}
            </div>
          </div>
        </div>

        {/* Actions */}
        <div className="flex gap-3 pt-4 border-t border-gray-200">
          <button
            type="button"
            onClick={onClose}
            className="flex-1 px-4 py-2 border border-gray-300 rounded-lg text-gray-700 hover:bg-gray-50 transition disabled:opacity-50"
            disabled={loading}
          >
            Cancelar
          </button>
          <button
            type="submit"
            className="flex-1 px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 transition disabled:opacity-50 flex items-center justify-center"
            disabled={loading}
          >
            {loading ? (
              <>
                <div className="animate-spin w-4 h-4 mr-2 border-2 border-white border-t-transparent rounded-full" />
                Guardando...
              </>
            ) : (
              <>
                <Save className="w-4 h-4 mr-2" />
                Guardar Cambios
              </>
            )}
          </button>
        </div>
      </form>
    </div>
  </div>
  );
};

export default ProductEditModal;
