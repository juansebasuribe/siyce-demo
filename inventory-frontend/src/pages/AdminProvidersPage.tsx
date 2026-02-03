import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { ArrowLeft, Home, Save, XCircle } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import AdminTopNav from '../shared/components/layout/AdminTopNav';
import { providerService } from '../shared/services/providerService';
import type { Provider, ProviderCreate, IdentificationType } from '../shared/types/product.types';
import { ProviderList } from '../features/providers/components/ProviderList';

type TabKey = 'active' | 'inactive';

const EMPTY_FORM: ProviderCreate = {
  name: '',
  identification_type: 'nit',
  identification_number: '',
  address: '',
  phone_number: '',
  email: '',
  contact_person: '',
  website: '',
  notes: '',
};

const identificationOptions: Array<{ value: IdentificationType; label: string }> = [
  { value: 'nit', label: 'NIT' },
  { value: 'cc', label: 'Cédula' },
  { value: 'ce', label: 'Cédula Extranjería' },
  { value: 'pasaporte', label: 'Pasaporte' },
  { value: 'otros', label: 'Otros' },
];

const AdminProvidersPage: React.FC = () => {
  const navigate = useNavigate();
  const [tab, setTab] = useState<TabKey>('active');
  const [formData, setFormData] = useState<ProviderCreate>(EMPTY_FORM);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [listKey, setListKey] = useState(0);

  const [inactiveProviders, setInactiveProviders] = useState<Provider[]>([]);
  const [inactiveLoading, setInactiveLoading] = useState(false);
  const [inactiveError, setInactiveError] = useState<string | null>(null);
  const [inactivePage, setInactivePage] = useState(1);
  const [inactiveTotalPages, setInactiveTotalPages] = useState(1);
  const [inactiveSearch, setInactiveSearch] = useState('');

  const isEditing = editingId !== null;

  const resetForm = () => {
    setFormData(EMPTY_FORM);
    setEditingId(null);
    setFormError(null);
  };

  const refreshActiveList = () => {
    setListKey(prev => prev + 1);
  };

  const loadInactive = useCallback(async (page = inactivePage, search = inactiveSearch) => {
    try {
      setInactiveLoading(true);
      setInactiveError(null);
      const response = await providerService.getInactiveProviders({
        page,
        page_size: 12,
        search: search || undefined,
        ordering: '-creation_date',
      });
      setInactiveProviders(response.results || []);
      setInactivePage(page);
      setInactiveTotalPages(Math.max(1, Math.ceil(response.count / 12)));
    } catch (error: any) {
      setInactiveError(error.message || 'Error al cargar proveedores inactivos');
      setInactiveProviders([]);
    } finally {
      setInactiveLoading(false);
    }
  }, [inactivePage, inactiveSearch]);

  useEffect(() => {
    if (tab === 'inactive') {
      void loadInactive(1, inactiveSearch);
    }
  }, [tab, loadInactive, inactiveSearch]);

  const handleEditProvider = (provider: Provider) => {
    setEditingId(provider.id);
    setFormData({
      name: provider.name || '',
      identification_type: provider.identification_type || 'nit',
      identification_number: provider.identification_number || '',
      address: provider.address || '',
      phone_number: provider.phone_number || '',
      email: provider.email || '',
      contact_person: provider.contact_person || '',
      website: provider.website || '',
      notes: provider.notes || '',
    });
    setFormError(null);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const handleDeleteProvider = async (provider: Provider) => {
    const confirmed = window.confirm(
      `¿Eliminar el proveedor "${provider.name}"?\n\nEsta acción lo deja como inactivo.`
    );
    if (!confirmed) return;

    try {
      await providerService.deleteProvider(provider.id);
      refreshActiveList();
      if (tab === 'inactive') {
        void loadInactive(1, inactiveSearch);
      }
    } catch (error: any) {
      setFormError(error.message || 'No se pudo eliminar el proveedor');
    }
  };

  const handleRestoreProvider = async (provider: Provider) => {
    try {
      await providerService.restoreProvider(provider.id);
      refreshActiveList();
      void loadInactive(inactivePage, inactiveSearch);
    } catch (error: any) {
      setInactiveError(error.message || 'No se pudo restaurar el proveedor');
    }
  };

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setFormError(null);

    if (!formData.name.trim() || !formData.identification_number.trim()) {
      setFormError('Nombre y número de identificación son obligatorios.');
      return;
    }

    try {
      setSaving(true);
      if (isEditing && editingId) {
        await providerService.updateProvider(editingId, formData);
      } else {
        await providerService.createProvider(formData);
      }
      resetForm();
      refreshActiveList();
    } catch (error: any) {
      setFormError(error.message || 'No se pudo guardar el proveedor');
    } finally {
      setSaving(false);
    }
  };

  const inactivePagination = useMemo(() => {
    if (inactiveTotalPages <= 1) return null;
    return (
      <div className="flex items-center justify-between pt-4">
        <button
          type="button"
          onClick={() => loadInactive(Math.max(1, inactivePage - 1))}
          disabled={inactivePage === 1 || inactiveLoading}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm text-gray-600 disabled:opacity-50"
        >
          Anterior
        </button>
        <span className="text-sm text-gray-600">
          Página {inactivePage} de {inactiveTotalPages}
        </span>
        <button
          type="button"
          onClick={() => loadInactive(Math.min(inactiveTotalPages, inactivePage + 1))}
          disabled={inactivePage === inactiveTotalPages || inactiveLoading}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm text-gray-600 disabled:opacity-50"
        >
          Siguiente
        </button>
      </div>
    );
  }, [inactiveTotalPages, inactivePage, inactiveLoading, loadInactive]);

  return (
    <div className="min-h-screen bg-gray-50 admin-shell">
      <AdminTopNav />
      <div className="px-4 py-6 lg:px-8 space-y-6">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <div className="flex items-center gap-2 text-sm text-gray-500 mb-2">
              <button
                type="button"
                onClick={() => navigate('/panel')}
                className="inline-flex items-center gap-1 hover:text-gray-800"
              >
                <Home className="h-4 w-4" />
                Inicio
              </button>
              <span className="text-gray-300">/</span>
              <span className="font-medium text-gray-700">Proveedores</span>
            </div>
            <h1 className="text-2xl font-bold text-gray-900">Gestión de Proveedores</h1>
            <p className="text-sm text-gray-500">
              Administra proveedores, calificaciones y estado (activos/inactivos).
            </p>
          </div>
        </div>

        <div className="grid gap-6 lg:grid-cols-[360px,1fr]">
          <div className="bg-white rounded-xl border border-gray-200 p-6 shadow-sm">
            <h2 className="text-lg font-semibold text-gray-900 mb-4">
              {isEditing ? 'Editar proveedor' : 'Nuevo proveedor'}
            </h2>
            {formError && (
              <div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
                {formError}
              </div>
            )}
            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="text-sm font-medium text-gray-700">Nombre *</label>
                <input
                  type="text"
                  value={formData.name}
                  onChange={(e) =>
                    setFormData({ ...formData, name: e.target.value.toUpperCase() })
                  }
                  className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                />
              </div>
              <div>
                <label className="text-sm font-medium text-gray-700">Tipo identificación *</label>
                <select
                  value={formData.identification_type}
                  onChange={(e) =>
                    setFormData({
                      ...formData,
                      identification_type: e.target.value as IdentificationType,
                    })
                  }
                  className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                >
                  {identificationOptions.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-sm font-medium text-gray-700">Número identificación *</label>
                <input
                  type="text"
                  value={formData.identification_number}
                  onChange={(e) =>
                    setFormData({
                      ...formData,
                      identification_number: e.target.value.toUpperCase(),
                    })
                  }
                  className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                />
              </div>
              <div>
                <label className="text-sm font-medium text-gray-700">Dirección</label>
                <input
                  type="text"
                  value={formData.address || ''}
                  onChange={(e) =>
                    setFormData({ ...formData, address: e.target.value.toUpperCase() })
                  }
                  className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                />
              </div>
              <div>
                <label className="text-sm font-medium text-gray-700">Teléfono</label>
                <input
                  type="text"
                  value={formData.phone_number || ''}
                  onChange={(e) =>
                    setFormData({ ...formData, phone_number: e.target.value.toUpperCase() })
                  }
                  className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                />
              </div>
              <div>
                <label className="text-sm font-medium text-gray-700">Email</label>
                <input
                  type="email"
                  value={formData.email || ''}
                  onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                  className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                />
              </div>
              <div>
                <label className="text-sm font-medium text-gray-700">Persona de contacto</label>
                <input
                  type="text"
                  value={formData.contact_person || ''}
                  onChange={(e) =>
                    setFormData({ ...formData, contact_person: e.target.value.toUpperCase() })
                  }
                  className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                />
              </div>
              <div>
                <label className="text-sm font-medium text-gray-700">Sitio web</label>
                <input
                  type="url"
                  value={formData.website || ''}
                  onChange={(e) => setFormData({ ...formData, website: e.target.value })}
                  className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                />
              </div>
              <div>
                <label className="text-sm font-medium text-gray-700">Notas</label>
                <textarea
                  value={formData.notes || ''}
                  onChange={(e) =>
                    setFormData({ ...formData, notes: e.target.value.toUpperCase() })
                  }
                  rows={3}
                  className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                />
              </div>
              <div className="flex items-center gap-2 pt-2">
                <button
                  type="submit"
                  disabled={saving}
                  className="inline-flex flex-1 items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
                >
                  <Save className="h-4 w-4" />
                  {saving ? 'Guardando...' : isEditing ? 'Actualizar' : 'Crear'}
                </button>
                {isEditing && (
                  <button
                    type="button"
                    onClick={resetForm}
                    className="inline-flex items-center gap-2 rounded-lg border border-gray-300 px-4 py-2 text-sm font-medium text-gray-600 hover:bg-gray-50"
                  >
                    <XCircle className="h-4 w-4" />
                    Cancelar
                  </button>
                )}
              </div>
            </form>
          </div>

          <div className="space-y-4">
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setTab('active')}
                className={`rounded-full px-4 py-2 text-sm font-semibold transition-colors ${
                  tab === 'active'
                    ? 'bg-blue-600 text-white'
                    : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
                }`}
              >
                Activos
              </button>
              <button
                type="button"
                onClick={() => setTab('inactive')}
                className={`rounded-full px-4 py-2 text-sm font-semibold transition-colors ${
                  tab === 'inactive'
                    ? 'bg-blue-600 text-white'
                    : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
                }`}
              >
                Inactivos
              </button>
            </div>

            {tab === 'active' ? (
              <ProviderList
                key={listKey}
                onProviderEdit={handleEditProvider}
                onProviderDelete={handleDeleteProvider}
                showActions
              />
            ) : (
              <div className="space-y-4">
                <div className="bg-white rounded-lg border border-gray-200 p-4 shadow-sm">
                  <div className="flex flex-col gap-2 md:flex-row md:items-center md:justify-between">
                    <div className="text-sm text-gray-600">
                      Proveedores inactivos
                    </div>
                    <div className="flex items-center gap-2">
                      <input
                        type="text"
                        placeholder="Buscar inactivos..."
                        value={inactiveSearch}
                        onChange={(e) => setInactiveSearch(e.target.value)}
                        className="rounded-lg border border-gray-300 px-3 py-2 text-sm"
                      />
                      <button
                        type="button"
                        onClick={() => loadInactive(1, inactiveSearch)}
                        className="rounded-lg border border-gray-300 px-3 py-2 text-sm text-gray-600 hover:bg-gray-50"
                      >
                        Buscar
                      </button>
                    </div>
                  </div>
                </div>

                {inactiveLoading && (
                  <div className="flex items-center justify-center py-8">
                    <div className="h-8 w-8 animate-spin rounded-full border-b-2 border-blue-600"></div>
                  </div>
                )}

                {inactiveError && (
                  <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
                    {inactiveError}
                  </div>
                )}

                {!inactiveLoading && !inactiveError && inactiveProviders.length === 0 && (
                  <div className="rounded-lg border border-gray-200 bg-white px-4 py-6 text-center text-sm text-gray-500">
                    No hay proveedores inactivos.
                  </div>
                )}

                <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                  {inactiveProviders.map((provider) => (
                    <div key={provider.id} className="rounded-lg border border-gray-200 bg-white p-4">
                      <div className="flex items-start justify-between">
                        <div>
                          <h3 className="font-semibold text-gray-900">{provider.name}</h3>
                          <p className="text-xs text-gray-500">
                            {provider.identification_type.toUpperCase()} · {provider.identification_number}
                          </p>
                        </div>
                        <button
                          type="button"
                          onClick={() => handleRestoreProvider(provider)}
                          className="rounded-lg border border-emerald-600 px-3 py-1 text-xs font-medium text-emerald-600 hover:bg-emerald-50"
                        >
                          Restaurar
                        </button>
                      </div>
                      <div className="mt-2 text-sm text-gray-600">
                        {provider.email || provider.phone_number || 'Sin contacto'}
                      </div>
                    </div>
                  ))}
                </div>
                {inactivePagination}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default AdminProvidersPage;
