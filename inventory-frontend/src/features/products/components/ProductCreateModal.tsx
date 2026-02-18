// src/features/products/components/ProductCreateModal.tsx


import React, { useState, useEffect } from 'react';
import { X, Package, DollarSign, Hash, FileText, Tag, Upload, Image, Trash2, Users, Warehouse } from 'lucide-react';
import { inventoryService } from '../services/inventoryService';
import { productService } from '../services/productService';
import { categoryService } from '../services/categoryService';
import { providerService } from '../../../shared/services/providerService';
import warehouseService from '../../../shared/services/warehouseService';
import type { WarehouseLocation } from '../../../shared/services/warehouseService';
import type { ProductCreate, Provider } from '../../../shared/types/product.types';
import BarcodeScanner from './BarcodeScanner';


interface Category {
  id: number;
  name: string;
  description?: string;
  parent_id?: number;
  level: number;
  is_active: boolean;
  created_date: string;
  updated_date: string;
}

interface InventoryFormState {
  location: string;
  location_code: string;
  quantity: string;
  min_quantity: string;
  max_quantity: string;
  flooor: string;
  aisle: string;
  shelf: string;
  bin: string;
  columnn: string;
}

const INITIAL_INVENTORY_STATE: InventoryFormState = {
  location: '',
  location_code: '',
  quantity: '',
  min_quantity: '',
  max_quantity: '',
  flooor: '',
  aisle: '',
  shelf: '',
  bin: '',
  columnn: ''
};

interface ProductCreateModalProps {
  isOpen: boolean;
  onClose: () => void;
  onProductCreated: (product: any) => void;
  onNotify?: (type: 'success' | 'error', message: string) => void;
}

export const ProductCreateModal: React.FC<ProductCreateModalProps> = ({
  isOpen,
  onClose,
  onProductCreated,
  onNotify
}) => {
  // TEMPORAL: Deshabilitar imágenes adicionales hasta que se arregle el backend
  const ENABLE_ADDITIONAL_IMAGES = false;
  
  const [formData, setFormData] = useState<ProductCreate>({
    name: '',
    description: '',
    bar_code: '',
    retail_price: '' as unknown as number,
    wholesale_price: '' as unknown as number,
    cost_price: '' as unknown as number,
    category: 1,
    provider: undefined
  });

  const [categories, setCategories] = useState<Category[]>([]);
  const [providers, setProviders] = useState<Provider[]>([]);
  const [providersLoading, setProvidersLoading] = useState(false);
  const [loading, setLoading] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [mainImage, setMainImage] = useState<File | null>(null);
  const [mainImagePreview, setMainImagePreview] = useState<string>('');
  const [additionalImages, setAdditionalImages] = useState<File[]>([]);
  const [additionalImagePreviews, setAdditionalImagePreviews] = useState<string[]>([]);
  const [isScannerOpen, setIsScannerOpen] = useState(false);
  const [detectedCode, setDetectedCode] = useState('');
  const [locations, setLocations] = useState<WarehouseLocation[]>([]);
  const [locationsLoading, setLocationsLoading] = useState(false);
  const [inventoryData, setInventoryData] = useState<InventoryFormState>(INITIAL_INVENTORY_STATE);
  const [inventoryErrors, setInventoryErrors] = useState<Record<string, string>>({});

  const handleBarcodeDetected = (code: string) => {
    const cleanedCode = code.trim();
    console.log("Código detectado en modal:", cleanedCode);   // ← pon esto para debug

    setDetectedCode(cleanedCode);
    setFormData(prev => {
      const newData = { ...prev, bar_code: cleanedCode };
      console.log("Nuevo formData.bar_code:", newData.bar_code); // debug
      return newData;
    });
    setIsScannerOpen(false);
  };

  // Cargar categorías al montar el componente
  useEffect(() => {
    if (isOpen) {
      loadCategories();
      loadProviders();
      loadLocations();
    }
  }, [isOpen]);

  const loadCategories = async () => {
    try {
      const allCategories = await categoryService.getAllCategories();
      setCategories(allCategories);
    } catch (error) {
      console.error('Error loading categories:', error);
    }
  };

  const loadProviders = async () => {
    try {
      setProvidersLoading(true);
      const response = await providerService.getProviders({ active: true, page_size: 100 });
      setProviders(response.results || []);
    } catch (error) {
      console.error('Error loading providers:', error);
    } finally {
      setProvidersLoading(false);
    }
  };

  const loadLocations = async () => {
    try {
      setLocationsLoading(true);
      const response = await warehouseService.getLocations();
      setLocations(response || []);
    } catch (error) {
      console.error('Error loading ubicaciones:', error);
    } finally {
      setLocationsLoading(false);
    }
  };

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => {
    const { name, value, type } = e.target;
    const upperFields = new Set(['name']);

    const nextValue = type === 'number'
      ? (value === '' ? '' : parseFloat(value))
      : (upperFields.has(name) ? value.toUpperCase() : value);

    setFormData(prev => ({
      ...prev,
      [name]: nextValue as any
    }));

    // Limpiar error del campo cuando el usuario empiece a escribir
    if (errors[name]) {
      setErrors(prev => ({
        ...prev,
        [name]: ''
      }));
    }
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

  const handleInventoryFieldChange = (field: keyof InventoryFormState, value: string) => {
    setInventoryData(prev => {
      const next = { ...prev, [field]: value };
      if (field === 'location') {
        const selectedLocation = locations.find(loc => String(loc.id) === value);
        next.location_code = selectedLocation?.code || '';
      }
      return next;
    });
    if (inventoryErrors[field]) {
      setInventoryErrors(prev => {
        const next = { ...prev };
        delete next[field];
        return next;
      });
    }
  };

  const parseNumericInput = (value: string): number | undefined => {
    const trimmed = value.trim();
    if (!trimmed) {
      return undefined;
    }
    const parsed = Number(trimmed);
    return Number.isFinite(parsed) ? parsed : undefined;
  };

  const resetInventoryForm = () => {
    setInventoryData(INITIAL_INVENTORY_STATE);
    setInventoryErrors({});
  };

  const optionalText = (value: string): string | undefined => {
    const trimmed = value.trim();
    return trimmed ? trimmed : undefined;
  };

  // Funciones para manejar imágenes
  const handleMainImageChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      // Validar tipo de archivo
      if (!file.type.startsWith('image/')) {
        setErrors(prev => ({ ...prev, main_image: 'Por favor selecciona un archivo de imagen válido' }));
        return;
      }

      // Validar tamaño (máximo 5MB)
      if (file.size > 5 * 1024 * 1024) {
        setErrors(prev => ({ ...prev, main_image: 'La imagen debe ser menor a 5MB' }));
        return;
      }

      setMainImage(file);
      
      // Crear preview
      const reader = new FileReader();
      reader.onload = (e) => {
        setMainImagePreview(e.target?.result as string);
      };
      reader.readAsDataURL(file);

      // Limpiar error
      if (errors.main_image) {
        setErrors(prev => ({ ...prev, main_image: '' }));
      }
    }
  };

  const handleAdditionalImagesChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []);
    
    // Validar que no excedan 4 imágenes adicionales
    if (additionalImages.length + files.length > 4) {
      setErrors(prev => ({ ...prev, additional_images: 'Máximo 4 imágenes adicionales permitidas' }));
      return;
    }

    // Validar cada archivo
    const validFiles: File[] = [];
    const newPreviews: string[] = [];

    files.forEach(file => {
      if (!file.type.startsWith('image/')) {
        setErrors(prev => ({ ...prev, additional_images: 'Todos los archivos deben ser imágenes válidas' }));
        return;
      }

      if (file.size > 5 * 1024 * 1024) {
        setErrors(prev => ({ ...prev, additional_images: 'Cada imagen debe ser menor a 5MB' }));
        return;
      }

      validFiles.push(file);

      // Crear preview
      const reader = new FileReader();
      reader.onload = (e) => {
        newPreviews.push(e.target?.result as string);
        if (newPreviews.length === validFiles.length) {
          setAdditionalImagePreviews(prev => [...prev, ...newPreviews]);
        }
      };
      reader.readAsDataURL(file);
    });

    setAdditionalImages(prev => [...prev, ...validFiles]);
    
    // Limpiar error
    if (errors.additional_images) {
      setErrors(prev => ({ ...prev, additional_images: '' }));
    }
  };

  const removeMainImage = () => {
    setMainImage(null);
    setMainImagePreview('');
  };

  const removeAdditionalImage = (index: number) => {
    setAdditionalImages(prev => prev.filter((_, i) => i !== index));
    setAdditionalImagePreviews(prev => prev.filter((_, i) => i !== index));
  };

  const validateForm = (): boolean => {
    const newErrors: Record<string, string> = {};

    if (!formData.bar_code.trim()) {
      newErrors.bar_code = 'El código de barras es requerido';
    }

    if (!formData.name.trim()) {
      newErrors.name = 'El nombre es requerido';
    }

    if (formData.retail_price <= 0) {
      newErrors.retail_price = 'El precio debe ser mayor a 0';
    }

    if (formData.cost_price < 0) {
      newErrors.cost_price = 'El costo no puede ser negativo';
    }
    if (formData.wholesale_price !== undefined && formData.wholesale_price < 0) {
      newErrors.wholesale_price = 'El precio por mayor no puede ser negativo';
    }

    // NOTA: minimum_stock y maximum_stock se configuran en InventoryItem, no aquí

    if (!formData.category) {
      newErrors.category = 'Debe seleccionar una categoría';
    }
    if (!formData.provider) {
      newErrors.provider = 'Debe seleccionar un proveedor';
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    setInventoryErrors({});

    const quantityInput = inventoryData.quantity.trim();
    const quantityValue = parseNumericInput(inventoryData.quantity);
    const wantsInventory = quantityValue !== undefined && quantityValue > 0;

    if (quantityInput && quantityValue === undefined) {
      setInventoryErrors({ quantity: 'Ingresa un número válido para la cantidad' });
      return;
    }

    if (wantsInventory && !inventoryData.location) {
      setInventoryErrors({ location: 'Selecciona una ubicación para el inventario inicial' });
      return;
    }

    if (!validateForm()) {
      return;
    }

    setLoading(true);
    try {
      const retailPrice =
        typeof formData.retail_price === 'number' ? formData.retail_price : 0;
      const costPrice =
        typeof formData.cost_price === 'number' ? formData.cost_price : 0;
      const wholesalePrice =
        typeof formData.wholesale_price === 'number' ? formData.wholesale_price : 0;

      // Preparar datos del producto con imágenes
      const productData: ProductCreate = {
        ...formData,
        retail_price: retailPrice,
        wholesale_price: wholesalePrice,
        cost_price: costPrice,
        main_image: mainImage || undefined,
        additional_images: ENABLE_ADDITIONAL_IMAGES && additionalImages.length > 0 ? additionalImages.map((file, index) => ({
          image: file,
          order: index + 1,
          is_active: true
        })) : undefined
      };

      const newProduct = await productService.createProduct(productData);
      
      if (newProduct) {
        let notifyType: 'success' | 'error' = 'success';
        const notifyMessages: string[] = [];

        if (wantsInventory) {
          const inventoryPayload: Parameters<typeof inventoryService.createInventoryItem>[0] = {
            product: newProduct.id,
            location: Number(inventoryData.location),
          };
          const minStock = parseNumericInput(inventoryData.min_quantity);
          if (minStock !== undefined) {
            inventoryPayload.min_quantity = minStock;
          }
          const maxStock = parseNumericInput(inventoryData.max_quantity);
          if (maxStock !== undefined) {
            inventoryPayload.max_quantity = maxStock;
          }

          const flooorValue = optionalText(inventoryData.flooor);
          const aisleValue = optionalText(inventoryData.aisle);
          const shelfValue = optionalText(inventoryData.shelf);
          const binValue = optionalText(inventoryData.bin);
          const columnnValue = optionalText(inventoryData.columnn);

          if (flooorValue) inventoryPayload.flooor = flooorValue;
          if (aisleValue) inventoryPayload.aisle = aisleValue;
          if (shelfValue) inventoryPayload.shelf = shelfValue;
          if (binValue) inventoryPayload.bin = binValue;
          if (columnnValue) inventoryPayload.columnn = columnnValue;

          const selectedLocation = locations.find(loc => String(loc.id) === inventoryData.location);
          const toLocationCode = inventoryData.location_code || selectedLocation?.code || '';
          const shouldCreateMovement = Boolean(toLocationCode);

          if (!shouldCreateMovement) {
            inventoryPayload.quantity = quantityValue ?? 0;
          }

          try {
            await inventoryService.createInventoryItem(inventoryPayload);
            notifyMessages.push('Inventario inicial registrado.');

            if (shouldCreateMovement) {
              try {
                await inventoryService.createMovement({
                  movement_type: 'entry',
                  product_barcode: newProduct.bar_code || formData.bar_code,
                  quantity: quantityValue ?? 0,
                  to_location_code: toLocationCode,
                  flooor: flooorValue,
                  aisle: aisleValue,
                  shelf: shelfValue,
                  bin: binValue,
                  columnn: columnnValue
                });
                notifyMessages.push('Movimiento de entrada registrado.');
              } catch (movementError: any) {
                notifyType = 'error';
                const reason = movementError?.message || 'no se pudo registrar el movimiento.';
                notifyMessages.push(`Producto creado, pero el movimiento no se registró: ${reason}`);
              }
            }
          } catch (inventoryError: any) {
            notifyType = 'error';
            const reason = inventoryError?.message || 'verifica la ubicación y vuelva a intentarlo.';
            notifyMessages.push(`Producto creado, pero no se pudo registrar el inventario inicial: ${reason}`);
          }
        } else {
          notifyMessages.push('Producto creado correctamente.');
        }

        setFormData({
          name: '',
          description: '',
          bar_code: '',
          retail_price: '' as unknown as number,
          wholesale_price: '' as unknown as number,
          cost_price: '' as unknown as number,
          category: 1,
          provider: undefined
        });
        setErrors({});
        resetInventoryForm();
        
        setMainImage(null);
        setMainImagePreview('');
        setAdditionalImages([]);
        setAdditionalImagePreviews([]);

        if (notifyMessages.length) {
          onNotify?.(notifyType, notifyMessages.join(' '));
        }

        onProductCreated(newProduct);
        onClose();
      }
    } catch (error: any) {
      console.error('Error creating product:', error);
      
      if (error.response?.data) {
        const serverErrors: Record<string, string> = {};
        Object.keys(error.response.data).forEach(key => {
          if (Array.isArray(error.response.data[key])) {
            serverErrors[key] = error.response.data[key][0];
          } else {
            serverErrors[key] = error.response.data[key];
          }
        });
        setErrors(serverErrors);
      } else {
        setErrors({ general: 'Error al crear el producto. Intenta nuevamente.' });
      }
    } finally {
      setLoading(false);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 bg-black/50 backdrop-blur-sm flex items-center justify-center z-50 p-4">
      <div className="bg-white rounded-xl max-w-2xl w-full max-h-screen overflow-y-auto shadow-2xl">
        <div className="sticky top-0 bg-white border-b border-gray-200 px-6 py-4 rounded-t-xl">
          <div className="flex justify-between items-center">
            <div className="flex items-center space-x-3">
              <div className="w-8 h-8 bg-gradient-to-r from-green-500 to-blue-500 rounded-lg flex items-center justify-center">
                <Package className="w-4 h-4 text-white" />
              </div>
              <div>
                <h2 className="text-xl font-bold text-gray-900">Crear Nuevo Producto</h2>
                <p className="text-sm text-gray-500">Agregar producto al catálogo</p>
              </div>
            </div>
            <button
              onClick={onClose}
              className="text-gray-400 hover:text-gray-600 p-2 hover:bg-gray-100 rounded-lg transition-colors"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-6">
          {/* Error general */}
          {errors.general && (
            <div className="bg-red-50 border border-red-200 rounded-lg p-4">
              <p className="text-red-600 text-sm">{errors.general}</p>
            </div>
          )}

          {/* Grid de campos principales */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {/* Código de barras */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                <Hash className="w-4 h-4 inline mr-1" />
                Código de Barras *
              </label>
              <input
                type="text"
                name="bar_code"
                value={formData.bar_code}
                onChange={handleInputChange}
                className={`w-full px-4 py-3 border rounded-lg focus:ring-2 focus:ring-green-500 focus:border-transparent transition-colors ${
                  errors.bar_code ? 'border-red-300 bg-red-50' : 'border-gray-300'
                }`}
                placeholder="Ej: 123456789012"
                required
              />
              <div className="mt-2 flex items-center gap-2">
              <button
                type="button"
                onClick={() => setIsScannerOpen(true)}
                className="inline-flex items-center px-3 py-2 bg-cyan-600 text-white rounded-lg text-sm font-medium hover:bg-cyan-500 transition"
              >
                Escanear código
              </button>
              {detectedCode && (
                <span className="text-xs text-emerald-600 font-semibold">
                  Último código detectado: {detectedCode}
                </span>
              )}
            </div>
            {isScannerOpen && (
              <BarcodeScanner
                onScan={handleBarcodeDetected}
              />
            )}
              {errors.bar_code && <p className="text-red-500 text-xs mt-1">{errors.bar_code}</p>}
            </div>

            {/* Nombre del producto */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                <Package className="w-4 h-4 inline mr-1" />
                Nombre del Producto *
              </label>
              <input
                type="text"
                name="name"
                value={formData.name}
                onChange={handleInputChange}
                className={`w-full px-4 py-3 border rounded-lg focus:ring-2 focus:ring-green-500 focus:border-transparent transition-colors ${
                  errors.name ? 'border-red-300 bg-red-50' : 'border-gray-300'
                }`}
                placeholder="Nombre del producto"
                required
              />
              {errors.name && <p className="text-red-500 text-xs mt-1">{errors.name}</p>}
            </div>


            {/* Costo */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                <DollarSign className="w-4 h-4 inline mr-1" />
                Costo
              </label>
              <input
                type="number"
                name="cost_price"
                value={formData.cost_price ? formData.cost_price : ''}
                onChange={handleInputChange}
                step="0.01"
                min="0"
                className={`w-full px-4 py-3 border rounded-lg focus:ring-2 focus:ring-green-500 focus:border-transparent transition-colors ${
                  errors.cost_price ? 'border-red-300 bg-red-50' : 'border-gray-300'
                }`}
                placeholder="0.00"
              />
              {errors.cost_price && <p className="text-red-500 text-xs mt-1">{errors.cost_price}</p>}
            </div>

            {/* Precio por mayor */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                <DollarSign className="w-4 h-4 inline mr-1" />
                Precio distribuidor
              </label>
              <input
                type="number"
                name="wholesale_price"
                value={formData.wholesale_price ? formData.wholesale_price : ''}
                onChange={handleInputChange}
                step="0.01"
                min="0"
                className={`w-full px-4 py-3 border rounded-lg focus:ring-2 focus:ring-green-500 focus:border-transparent transition-colors ${
                  errors.wholesale_price ? 'border-red-300 bg-red-50' : 'border-gray-300'
                }`}
                placeholder="0.00"
              />
              {errors.wholesale_price && <p className="text-red-500 text-xs mt-1">{errors.wholesale_price}</p>}
            </div>

            {/* Precio */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                <DollarSign className="w-4 h-4 inline mr-1" />
                Precio detal
              </label>
              <input
                type="number"
                name="retail_price"
                value={formData.retail_price ? formData.retail_price : ''}
                onChange={handleInputChange}
                step="0.01"
                min="0"
                className={`w-full px-4 py-3 border rounded-lg focus:ring-2 focus:ring-green-500 focus:border-transparent transition-colors ${
                  errors.retail_price ? 'border-red-300 bg-red-50' : 'border-gray-300'
                }`}
                placeholder="0.00"
                required
              />
              {errors.retail_price && <p className="text-red-500 text-xs mt-1">{errors.retail_price}</p>}
            </div>

            

            

            {/* Categoría */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                  <Tag className="w-4 h-4 inline mr-1" />
                  Categoría *
                </label>
              <select
                name="category"
                value={formData.category}
                onChange={handleInputChange}
                className={`w-full px-4 py-3 border rounded-lg focus:ring-2 focus:ring-green-500 focus:border-transparent transition-colors ${
                  errors.category ? 'border-red-300 bg-red-50' : 'border-gray-300'
                }`}
                required
              >
                <option value="">Seleccionar categoría</option>
                {categories.map(category => (
                  <option key={category.id} value={category.id}>
                    {category.name}
                  </option>
                ))}
              </select>
              {errors.category && <p className="text-red-500 text-xs mt-1">{errors.category}</p>}
            </div>

            {/* Proveedor */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                  <Users className="w-4 h-4 inline mr-1" />
                  Proveedor *
                </label>
              <select
                name="provider"
                value={formData.provider ?? ''}
                onChange={handleProviderChange}
                className={`w-full px-4 py-3 border rounded-lg focus:ring-2 focus:ring-green-500 focus:border-transparent transition-colors ${
                  errors.provider ? 'border-red-300 bg-red-50' : 'border-gray-300'
                }`}
                required
                disabled={providersLoading}
              >
                <option value="">
                  {providersLoading ? 'Cargando proveedores...' : 'Seleccionar proveedor'}
                </option>
                {providers.map(provider => (
                  <option key={provider.id} value={provider.id}>
                    {provider.name}
                  </option>
                ))}
              </select>
              {errors.provider && <p className="text-red-500 text-xs mt-1">{errors.provider}</p>}
            </div>
          </div>

          {/* Inventario inicial */}
          <div className="space-y-3 rounded-2xl border border-dashed border-gray-200 bg-slate-50/70 p-4">
            <div className="flex items-center gap-2 text-sm font-semibold text-gray-700">
              <Warehouse className="w-4 h-4 text-gray-500" />
              <span>Inventario inicial</span>
            </div>
            <p className="text-xs text-gray-500">
              Completa ubicación y cantidad para crear el primer registro de inventario desde aquí.
            </p>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-gray-600 mb-1">Ubicación</label>
                <select
                  value={inventoryData.location}
                  onChange={(e) => handleInventoryFieldChange('location', e.target.value)}
                  className={`w-full px-3 py-2 border rounded-lg text-sm transition-colors focus:ring-2 focus:ring-green-500 focus:border-transparent ${
                    inventoryErrors.location ? 'border-red-300 bg-red-50' : 'border-gray-300 bg-white'
                  }`}
                  disabled={locationsLoading}
                >
                  <option value="">
                    {locationsLoading ? 'Cargando ubicaciones...' : 'Seleccionar ubicación'}
                  </option>
                  {locations.map(location => (
                    <option key={location.id} value={location.id}>
                      {location.name} {location.code ? `(${location.code})` : ''}
                    </option>
                  ))}
                </select>
                {inventoryErrors.location && (
                  <p className="text-red-500 text-xs mt-1">{inventoryErrors.location}</p>
                )}
              </div>
              <div>
                <label className="block text-xs font-semibold text-gray-600 mb-1">Cantidad inicial</label>
                <input
                  type="number"
                  min="0"
                  step="1"
                  value={inventoryData.quantity}
                  onChange={(e) => handleInventoryFieldChange('quantity', e.target.value)}
                  className={`w-full px-3 py-2 border rounded-lg text-sm transition-colors focus:ring-2 focus:ring-green-500 focus:border-transparent ${
                    inventoryErrors.quantity ? 'border-red-300 bg-red-50' : 'border-gray-300 bg-white'
                  }`}
                  placeholder="Ej. 10"
                />
                {inventoryErrors.quantity && (
                  <p className="text-red-500 text-xs mt-1">{inventoryErrors.quantity}</p>
                )}
              </div>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-gray-600 mb-1">Stock mínimo (opcional)</label>
                <input
                  type="number"
                  min="0"
                  step="1"
                  value={inventoryData.min_quantity}
                  onChange={(e) => handleInventoryFieldChange('min_quantity', e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:border-transparent transition-colors"
                  placeholder="Ej. 5"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-gray-600 mb-1">Stock máximo (opcional)</label>
                <input
                  type="number"
                  min="0"
                  step="1"
                  value={inventoryData.max_quantity}
                  onChange={(e) => handleInventoryFieldChange('max_quantity', e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:border-transparent transition-colors"
                  placeholder="Ej. 20"
                />
              </div>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-gray-600 mb-1">Piso (flooor)</label>
                <input
                  type="text"
                  value={inventoryData.flooor}
                  onChange={(e) => handleInventoryFieldChange('flooor', e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:border-transparent transition-colors"
                  placeholder="Piso, ej. F1"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-gray-600 mb-1">Pasillo (aisle)</label>
                <input
                  type="text"
                  value={inventoryData.aisle}
                  onChange={(e) => handleInventoryFieldChange('aisle', e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:border-transparent transition-colors"
                  placeholder="Pasillo, ej. A2"
                />
              </div>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-gray-600 mb-1">Estante (shelf)</label>
                <input
                  type="text"
                  value={inventoryData.shelf}
                  onChange={(e) => handleInventoryFieldChange('shelf', e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:border-transparent transition-colors"
                  placeholder="Estante, ej. S3"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-gray-600 mb-1">Fila (bin)</label>
                <input
                  type="text"
                  value={inventoryData.bin}
                  onChange={(e) => handleInventoryFieldChange('bin', e.target.value)}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:border-transparent transition-colors"
                  placeholder="Fila/Bin, ej. B1"
                />
              </div>
            </div>
            <div>
              <label className="block text-xs font-semibold text-gray-600 mb-1">Columna (columnn)</label>
              <input
                type="text"
                value={inventoryData.columnn}
                onChange={(e) => handleInventoryFieldChange('columnn', e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:border-transparent transition-colors"
                placeholder="Columna, ej. C4"
              />
            </div>
          </div>

          {/* Descripción */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              <FileText className="w-4 h-4 inline mr-1" />
              Descripción
            </label>
            <textarea
              name="description"
              value={formData.description}
              onChange={handleInputChange}
              rows={4}
              className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-green-500 focus:border-transparent transition-colors"
              placeholder="Descripción detallada del producto..."
            />
          </div>

          {/* Sección de imágenes */}
          <div className="space-y-6">
            <h3 className="text-lg font-semibold text-gray-900 flex items-center">
              <Image className="w-5 h-5 mr-2" />
              Imágenes del Producto
            </h3>

            {/* Imagen principal */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Imagen Principal
              </label>
              <div className="space-y-4">
                {mainImagePreview ? (
                  <div className="relative inline-block">
                    <img
                      src={mainImagePreview}
                      alt="Imagen principal"
                      className="w-32 h-32 object-cover rounded-lg border border-gray-300"
                    />
                    <button
                      type="button"
                      onClick={removeMainImage}
                      className="absolute -top-2 -right-2 bg-red-500 text-white rounded-full p-1 hover:bg-red-600 transition-colors"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                ) : (
                  <div className="border-2 border-dashed border-gray-300 rounded-lg p-6 text-center hover:border-gray-400 transition-colors">
                    <Upload className="w-8 h-8 mx-auto text-gray-400 mb-2" />
                    <p className="text-sm text-gray-600 mb-2">Arrastra una imagen aquí o haz clic para seleccionar</p>
                    <input
                      type="file"
                      accept="image/*"
                      onChange={handleMainImageChange}
                      className="hidden"
                      id="main-image-input"
                    />
                    <label
                      htmlFor="main-image-input"
                      className="cursor-pointer inline-flex items-center px-4 py-2 border border-gray-300 rounded-md shadow-sm text-sm font-medium text-gray-700 bg-white hover:bg-gray-50 transition-colors"
                    >
                      <Upload className="w-4 h-4 mr-2" />
                      Seleccionar Imagen
                    </label>
                  </div>
                )}
                {errors.main_image && <p className="text-red-500 text-xs mt-1">{errors.main_image}</p>}
              </div>
            </div>

            {/* Imágenes adicionales */}
            {ENABLE_ADDITIONAL_IMAGES ? (
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Imágenes Adicionales (Máximo 4)
                </label>
                <div className="space-y-4">
                  {additionalImagePreviews.length > 0 && (
                    <div className="flex flex-wrap gap-4">
                      {additionalImagePreviews.map((preview, index) => (
                        <div key={index} className="relative">
                          <img
                            src={preview}
                            alt={`Imagen adicional ${index + 1}`}
                            className="w-24 h-24 object-cover rounded-lg border border-gray-300"
                          />
                          <button
                            type="button"
                            onClick={() => removeAdditionalImage(index)}
                            className="absolute -top-2 -right-2 bg-red-500 text-white rounded-full p-1 hover:bg-red-600 transition-colors"
                          >
                            <Trash2 className="w-3 h-3" />
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                  
                  {additionalImages.length < 4 && (
                    <div className="border-2 border-dashed border-gray-300 rounded-lg p-4 text-center hover:border-gray-400 transition-colors">
                      <Upload className="w-6 h-6 mx-auto text-gray-400 mb-2" />
                      <p className="text-xs text-gray-600 mb-2">Imágenes adicionales del producto</p>
                      <input
                        type="file"
                        accept="image/*"
                        multiple
                        onChange={handleAdditionalImagesChange}
                        className="hidden"
                        id="additional-images-input"
                      />
                      <label
                        htmlFor="additional-images-input"
                        className="cursor-pointer inline-flex items-center px-3 py-1 border border-gray-300 rounded-md shadow-sm text-xs font-medium text-gray-700 bg-white hover:bg-gray-50 transition-colors"
                      >
                        <Upload className="w-3 h-3 mr-1" />
                        Agregar Imágenes
                      </label>
                    </div>
                  )}
                  {errors.additional_images && <p className="text-red-500 text-xs mt-1">{errors.additional_images}</p>}
                </div>
              </div>
            ) : null}
          </div>

          {/* Botones */}
          <div className="flex space-x-4 pt-6 border-t border-gray-200">
            <button
              type="button"
              onClick={onClose}
              className="flex-1 px-6 py-3 border border-gray-300 text-gray-700 rounded-lg hover:bg-gray-50 transition-colors font-medium"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={loading}
              className="flex-1 px-6 py-3 bg-gradient-to-r from-green-600 to-blue-600 text-white rounded-lg hover:from-green-700 hover:to-blue-700 transition-all font-medium disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {loading ? 'Creando...' : 'Crear Producto'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
