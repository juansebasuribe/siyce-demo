import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  BarcodeFormat,
  BrowserMultiFormatReader,
  DecodeHintType,
  NotFoundException,
} from '@zxing/library';

interface BarcodeScannerProps {
  isOpen: boolean;
  onDetect: (code: string) => void;
  onClose: () => void;
  instructions?: string;
}

const BarcodeScanner: React.FC<BarcodeScannerProps> = ({
  isOpen,
  onDetect,
  onClose,
  instructions,
}) => {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const readerRef = useRef<BrowserMultiFormatReader | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [devices, setDevices] = useState<MediaDeviceInfo[]>([]);
  const [selectedDeviceId, setSelectedDeviceId] = useState<string | null>(null);
  const [scanKey, setScanKey] = useState(0);
  const [isEnumerating, setIsEnumerating] = useState(false);

  const hasMultipleDevices = useMemo(() => devices.length > 1, [devices.length]);

  const restart = () => {
    setScanKey((prev) => prev + 1);
    setMessage(null);
  };

  useEffect(() => {
    if (!isOpen) {
      setDevices([]);
      setSelectedDeviceId(null);
      return undefined;
    }

    let cancelled = false;
    setIsEnumerating(true);
    setMessage('Buscando cámaras disponibles...');

    const initDevices = async () => {
      try {
        await navigator.mediaDevices.getUserMedia({ video: true });
      } catch {
        // permiso denegado o no hay cámara, continuar para enumerar
      }

      try {
        const allDevices = await navigator.mediaDevices.enumerateDevices();
        if (cancelled) return;
        const videoInputs = allDevices.filter((device) => device.kind === 'videoinput');

        if (!videoInputs.length) {
          setMessage('No se detectaron cámaras disponibles.');
        } else {
          setDevices(videoInputs);
          const preferred = videoInputs.find((device) =>
            /back|rear|environment/gi.test(device.label)
          );
          setSelectedDeviceId((prev) =>
            prev && videoInputs.some((device) => device.deviceId === prev)
              ? prev
              : (preferred?.deviceId ?? videoInputs[0].deviceId)
          );
          setMessage(null);
        }
      } catch (err) {
        console.error('Error listando dispositivos de video:', err);
        setMessage('No pudimos acceder a las cámaras del dispositivo.');
      } finally {
        setIsEnumerating(false);
      }
    };

    initDevices();

    return () => {
      cancelled = true;
    };
  }, [isOpen]);

  useEffect(() => {
    if (!isOpen || !selectedDeviceId || !videoRef.current) {
      return undefined;
    }

    setMessage('Escaneando código...');
    const hints = new Map();
    hints.set(DecodeHintType.TRY_HARDER, true);
    hints.set(DecodeHintType.POSSIBLE_FORMATS, [
      BarcodeFormat.QR_CODE,
      BarcodeFormat.CODE_128,
      BarcodeFormat.CODE_39,
      BarcodeFormat.EAN_13,
      BarcodeFormat.EAN_8,
      BarcodeFormat.UPC_A,
      BarcodeFormat.UPC_E,
    ]);
    const reader = new BrowserMultiFormatReader(hints, 200);
    readerRef.current = reader;
    let active = true;

    const startScanner = async () => {
      try {
        const constraints = {
          video: {
            deviceId: { exact: selectedDeviceId },
            width: { ideal: 1280 },
            height: { ideal: 720 },
            facingMode: 'environment',
          },
        };
        await (reader as any).decodeFromVideoDevice(
          selectedDeviceId,
          videoRef.current,
          (result: any, error: any) => {
            if (!active) return;
            if (result) {
              active = false;
              onDetect(result.getText());
            } else if (error && !(error instanceof NotFoundException)) {
              console.error('Error leyendo código de barras:', error);
              setMessage('No fue posible leer el código. Intenta nuevamente.');
            }
          },
          constraints
        );
      } catch (err) {
        console.error('No se pudo iniciar el escáner:', err);
        setMessage('Tu navegador no permite acceder a la cámara o no hay permiso.');
      }
    };

    startScanner();

    return () => {
      active = false;
      reader.reset();
      reader.stopContinuousDecode();
      readerRef.current = null;
    };
  }, [isOpen, selectedDeviceId, scanKey, onDetect]);

  if (!isOpen) {
    return null;
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
      <div className="relative w-full max-w-lg rounded-2xl bg-white shadow-2xl">
        <div className="flex items-center justify-between px-5 py-3 border-b">
          <h3 className="text-lg font-semibold text-gray-900">Escanear código</h3>
          <button
            type="button"
            onClick={() => {
              onClose();
              readerRef.current?.reset();
            }}
            className="text-gray-400 hover:text-gray-700"
          >
            Cerrar
          </button>
        </div>
        <div className="p-4 space-y-3">
          <div className="h-64 rounded-xl border border-dashed border-gray-300 bg-black/80">
            <video
              ref={videoRef}
              className="h-full w-full object-cover rounded-xl"
              muted
              playsInline
              autoPlay
            />
          </div>
          {hasMultipleDevices && (
            <div className="flex items-center gap-2 text-sm text-gray-600">
              <label className="font-semibold">Cámara:</label>
              <select
                value={selectedDeviceId ?? ''}
                onChange={(event) => {
                  setSelectedDeviceId(event.target.value);
                  restart();
                }}
                className="rounded-lg border border-gray-200 px-3 py-1 text-sm"
              >
                {devices.map((device) => (
                  <option key={device.deviceId} value={device.deviceId}>
                    {device.label || `Cámara ${device.deviceId.slice(-4)}`}
                  </option>
                ))}
              </select>
              <button
                type="button"
                className="text-xs font-medium text-cyan-600 hover:underline"
                onClick={restart}
              >
                Reintentar
              </button>
            </div>
          )}
          <p className="text-sm text-gray-500">
            {instructions ??
              'Apunta con la cámara al código de barras. Mantén el teléfono estable y evita reflejos.'}
          </p>
          {(message || isEnumerating) && (
            <p className="text-sm font-medium text-amber-600">
              {isEnumerating ? 'Buscando cámaras...' : message}
            </p>
          )}
        </div>
      </div>
    </div>
  );
};

export default BarcodeScanner;
