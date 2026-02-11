import React, { useCallback, useEffect, useRef, useState } from 'react';
import { ShoppingCart } from 'lucide-react';

type Position = {
  top?: number;
  left?: number;
  bottom?: number;
  right?: number;
};

const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value));

export const DraggableCartButton: React.FC<{
  count: number;
  onClick: () => void;
}> = ({ count, onClick }) => {
  const buttonRef = useRef<HTMLButtonElement | null>(null);
  const [position, setPosition] = useState<Position>({ bottom: 10, right: 10 });
  const dragState = useRef({
    active: false,
    offsetX: 0,
    offsetY: 0
  });

  const handlePointerMove = useCallback((event: PointerEvent) => {
    if (!dragState.current.active) return;
    event.preventDefault();
    const button = buttonRef.current;
    if (!button) return;
    const pointerX = event.clientX;
    const pointerY = event.clientY;
    const buttonWidth = button.offsetWidth;
    const buttonHeight = button.offsetHeight;
    const newLeft = clamp(
      pointerX - dragState.current.offsetX,
      16,
      window.innerWidth - buttonWidth - 16
    );
    const newTop = clamp(
      pointerY - dragState.current.offsetY,
      16,
      window.innerHeight - buttonHeight - 16
    );
    setPosition({ top: newTop, left: newLeft });
  }, []);

  const handlePointerUp = useCallback(() => {
    if (!dragState.current.active) return;
    dragState.current.active = false;
    window.removeEventListener('pointermove', handlePointerMove);
    window.removeEventListener('pointerup', handlePointerUp);
    window.removeEventListener('pointercancel', handlePointerUp);
  }, [handlePointerMove]);

  const handlePointerDown = useCallback((event: React.PointerEvent<HTMLButtonElement>) => {
    event.preventDefault();
    const button = buttonRef.current;
    if (!button) return;
    const rect = button.getBoundingClientRect();
    dragState.current = {
      active: true,
      offsetX: event.clientX - rect.left,
      offsetY: event.clientY - rect.top
    };
    setPosition({ top: rect.top, left: rect.left });
    window.addEventListener('pointermove', handlePointerMove);
    window.addEventListener('pointerup', handlePointerUp);
    window.addEventListener('pointercancel', handlePointerUp);
  }, [handlePointerMove, handlePointerUp]);

  useEffect(() => {
    return () => {
      window.removeEventListener('pointermove', handlePointerMove);
      window.removeEventListener('pointerup', handlePointerUp);
      window.removeEventListener('pointercancel', handlePointerUp);
    };
  }, [handlePointerMove, handlePointerUp]);

  return (
    <button
      ref={buttonRef}
      onClick={onClick}
      onPointerDown={handlePointerDown}
      className="fixed z-50 w-12 h-12 bg-gradient-to-r from-blue-600 to-blue-700 text-white rounded-full shadow-2xl hover:shadow-3xl hover:scale-110 transition-all duration-300 flex items-center justify-center group cursor-grab touch-none"
      style={{ ...position, touchAction: 'none' }}
      type="button"
    >
      <ShoppingCart className="w-4 h-4 group-hover:scale-110 transition-transform" />
      {count > 0 && (
        <span className="absolute -top-1 -right-1 bg-red-500 text-white text-xs font-bold rounded-full w-6 h-6 flex items-center justify-center animate-pulse shadow-lg">
          {count}
        </span>
      )}
    </button>
  );
};
