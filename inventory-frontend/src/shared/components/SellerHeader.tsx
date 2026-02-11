import React, { useEffect, useRef, useState } from 'react';
import { Menu, Package } from 'lucide-react';

export interface SellerHeaderMenuItem {
  id: string;
  label: string;
  onClick: () => void;
}

export type StockFilter = 'all' | 'low' | 'out';

interface SellerHeaderProps {
  username?: string;
  menuItems: SellerHeaderMenuItem[];
  activeId?: string;
  showSearch?: boolean;
  searchValue?: string;
  searchPlaceholder?: string;
  onSearchChange?: (value: string) => void;
  onSearchSubmit?: () => void;
  categoryOptions?: { id: number; name: string }[];
  selectedCategory?: number | '';
  onCategoryChange?: (value: number | '') => void;
  stockFilter?: StockFilter;
  stockOptions?: { value: StockFilter; label: string }[];
  onStockChange?: (value: StockFilter) => void;
}

const SellerHeader: React.FC<SellerHeaderProps> = ({
  username,
  menuItems,
  activeId,
}) => {
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!menuOpen) return;
    const handler = (event: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(event.target as Node)) {
        setMenuOpen(false);
      }
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, [menuOpen]);

  const handleItemClick = (action: () => void) => {
    action();
    setMenuOpen(false);
  };


  return (
    <header className="sticky top-0 z-40 bg-white shadow-sm border-b border-gray-200">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
        <div className="flex items-center justify-between gap-4 flex-wrap">
          <div className="flex items-center gap-4">
            <div className="w-10 h-10 bg-blue-600 rounded-lg flex items-center justify-center">
              <Package className="w-6 h-6 text-white" />
            </div>
            <div>
              <h1 className="text-2xl font-bold text-gray-900">TITA Inventory</h1>
              <p className="text-sm text-gray-600">{username || 'Vendedor'}</p>
            </div>
          </div>

          <div className="flex flex-1 flex-col gap-3 sm:flex-row sm:items-center sm:justify-end">
                       
            <nav className="hidden sm:flex items-center gap-3">
              {menuItems.map((item) => (
                <button
                  key={item.id}
                  onClick={() => handleItemClick(item.onClick)}
                  className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors border ${
                    activeId === item.id
                      ? 'bg-blue-600 text-white border-blue-600'
                      : 'text-gray-600 border-transparent hover:border-gray-300 hover:text-gray-900'
                  }`}
                >
                  {item.label}
                </button>
              ))}
            </nav>
          </div>

          <div ref={menuRef} className="sm:hidden relative">
            <button
              onClick={() => setMenuOpen((prev) => !prev)}
              className="flex items-center gap-2 px-4 py-2 rounded-full border border-gray-200 hover:border-gray-300 hover:bg-gray-100 transition-colors"
              aria-expanded={menuOpen}
            >
              <Menu className="h-5 w-5 text-gray-700" />
              <span className="text-sm font-medium text-gray-700">Menú</span>
            </button>

            {menuOpen && (
              <div className="absolute right-0 mt-3 w-44 rounded-lg border border-gray-200 bg-white shadow-lg py-2 space-y-1">
                {menuItems.map((item) => (
                  <button
                    key={item.id}
                    onClick={() => handleItemClick(item.onClick)}
                    className="w-full text-left px-4 py-2 text-sm text-gray-700 hover:bg-gray-100"
                  >
                    {item.label}
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </header>
  );
};

export default SellerHeader;
