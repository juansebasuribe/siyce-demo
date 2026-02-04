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
  const [useFrontCamera, setUseFrontCamera] = useState(false);
  const lastScanRef = useRef<{ value: string; ts: number } | null>(null);
  const [torchOn, setTorchOn] = useState(false);
  const [supportsTorch, setSupportsTorch] = useState(false);
  const [scanMode, setScanMode] = useState<'auto' | 'numeric' | 'alpha'>('auto');
  const [streamRef, setStreamRef] = useState<MediaStream | null>(null);

  const hasMultipleDevices = useMemo(() => devices.length > 1, [devices.length]);
  const hasFrontCamera = useMemo(
    () => devices.some((device) => /front|user|frontal/gi.test(device.label)),
    [devices]
  );
  const hasBackCamera = useMemo(
    () => devices.some((device) => /back|rear|environment|trasera/gi.test(device.label)),
    [devices]
  );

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
            /back|rear|environment|trasera/gi.test(device.label)
          );
          const front = videoInputs.find((device) =>
            /front|user|frontal/gi.test(device.label)
          );
          setSelectedDeviceId((prev) =>
            prev && videoInputs.some((device) => device.deviceId === prev)
              ? prev
              : ((useFrontCamera ? front?.deviceId : preferred?.deviceId) ?? videoInputs[0].deviceId)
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
  }, [isOpen, useFrontCamera]);

  const pickCamera = (preferFront: boolean) => {
    if (!devices.length) return;
    const front = devices.find((device) => /front|user|frontal/gi.test(device.label));
    const back = devices.find((device) => /back|rear|environment|trasera/gi.test(device.label));
    const next = preferFront ? front?.deviceId : back?.deviceId;
    if (next) {
      setUseFrontCamera(preferFront);
      setSelectedDeviceId(next);
      restart();
    }
  };

  useEffect(() => {
    if (!isOpen || !selectedDeviceId || !videoRef.current) {
      return undefined;
    }

    setMessage('Escaneando código...');
    const hints = new Map();
    hints.set(DecodeHintType.TRY_HARDER, true);
    hints.set(DecodeHintType.ALSO_INVERTED, true);
    const formatMap = {
      auto: [
        BarcodeFormat.CODE_128,
        BarcodeFormat.CODE_39,
        BarcodeFormat.EAN_13,
        BarcodeFormat.EAN_8,
        BarcodeFormat.UPC_A,
        BarcodeFormat.UPC_E,
        BarcodeFormat.ITF,
      ],
      numeric: [
        BarcodeFormat.EAN_13,
        BarcodeFormat.EAN_8,
        BarcodeFormat.UPC_A,
        BarcodeFormat.UPC_E,
        BarcodeFormat.ITF,
      ],
      alpha: [
        BarcodeFormat.CODE_128,
        BarcodeFormat.CODE_39,
      ],
    };
    // Para evitar falsos positivos, usar formatos según modo
    hints.set(DecodeHintType.POSSIBLE_FORMATS, formatMap[scanMode]);
    const reader = new BrowserMultiFormatReader(hints, 100);
    readerRef.current = reader;
    let active = true;

    const startScanner = async () => {
      try {
        const constraints = {
          video: {
            deviceId: { exact: selectedDeviceId },
            width: { ideal: 1920 },
            height: { ideal: 1080 },
            frameRate: { ideal: 30 },
            facingMode: 'environment',
          },
        };
        const res = await (reader as any).decodeFromVideoDevice(
          selectedDeviceId,
          videoRef.current,
          (result: any, error: any) => {
            if (!active) return;
            if (result) {
              const text = result.getText().trim();
              // Validación básica: alfanumérico con guiones o numérico (EAN/UPC/ITF)
              const normalized = text.toUpperCase();
              const isAlphaNum = /^[A-Z0-9-]{4,}$/.test(normalized);
              const isNumeric = /^[0-9]{8,14}$/.test(text);
              const isValid =
                scanMode === 'numeric'
                  ? isNumeric
                  : scanMode === 'alpha'
                  ? isAlphaNum
                  : isAlphaNum || isNumeric;
              if (!isValid) {
                setMessage('Lectura inválida. Intenta nuevamente.');
                return;
              }

              const now = Date.now();
              const last = lastScanRef.current;
              if (last && last.value === text && now - last.ts < 1200) {
                active = false;
                onDetect(text);
                lastScanRef.current = null;
              } else {
                lastScanRef.current = { value: text, ts: now };
                setMessage(`Detectado: ${text}. Confirma manteniendo el código estable.`);
              }
            } else if (error && !(error instanceof NotFoundException)) {
              console.error('Error leyendo código de barras:', error);
              setMessage('No fue posible leer el código. Intenta nuevamente.');
            }
          },
          constraints
        );
        if (res?.stream) {
          setStreamRef(res.stream);
          const track = res.stream.getVideoTracks?.()[0];
          const caps = track?.getCapabilities?.();
          setSupportsTorch(Boolean(caps && 'torch' in caps));
        }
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
      if (streamRef) {
        streamRef.getTracks().forEach((t) => t.stop());
        setStreamRef(null);
      }
      readerRef.current = null;
    };
  }, [isOpen, selectedDeviceId, scanKey, onDetect, scanMode]);

  useEffect(() => {
    if (!streamRef) return;
    const track = streamRef.getVideoTracks?.()[0];
    if (!track || !supportsTorch) return;
    track.applyConstraints({ advanced: [{ torch: torchOn }] }).catch(() => {});
  }, [torchOn, supportsTorch, streamRef]);

  if (!isOpen) {
    return null;
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
      <div className="relative w-full max-w-lg rounded-2xl bg-white shadow-2xl">
        <style>
          {`
            @keyframes scanline {
              0% { transform: translateY(0); opacity: 0.2; }
              10% { opacity: 1; }
              50% { transform: translateY(220px); opacity: 0.9; }
              90% { opacity: 1; }
              100% { transform: translateY(0); opacity: 0.2; }
            }
          `}
        </style>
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
          <div className="relative h-64 rounded-xl border border-dashed border-gray-300 bg-black/80 overflow-hidden">
            <video
              ref={videoRef}
              className="h-full w-full object-cover rounded-xl"
              muted
              playsInline
              autoPlay
            />
            <div
              className="pointer-events-none absolute left-6 right-6 top-3 h-0.5 rounded-full bg-red-500 shadow-[0_0_10px_rgba(239,68,68,0.9)]"
              style={{ animation: 'scanline 2.6s ease-in-out infinite' }}
            />
            <div className="pointer-events-none absolute inset-4 rounded-lg border border-red-400/40" />
          </div>
          {devices.length > 0 && (
            <div className="flex items-center gap-2 text-sm text-gray-600">
              <label className="text-xs font-semibold text-gray-500">Modo:</label>
              <select
                value={scanMode}
                onChange={(e) => {
                  setScanMode(e.target.value as 'auto' | 'numeric' | 'alpha');
                  restart();
                }}
                className="rounded-lg border border-gray-200 px-2 py-1 text-xs"
              >
                <option value="auto">Auto</option>
                <option value="numeric">Numérico</option>
                <option value="alpha">Alfanumérico</option>
              </select>
              <button
                type="button"
                onClick={() => pickCamera(false)}
                disabled={!hasBackCamera}
                className={`rounded-lg border px-2 py-1 text-xs font-semibold ${
                  !useFrontCamera ? 'border-cyan-500 text-cyan-700' : 'border-gray-200 text-gray-500'
                } ${!hasBackCamera ? 'cursor-not-allowed opacity-50' : ''}`}
              >
                Trasera
              </button>
              <button
                type="button"
                onClick={() => pickCamera(true)}
                disabled={!hasFrontCamera}
                className={`rounded-lg border px-2 py-1 text-xs font-semibold ${
                  useFrontCamera ? 'border-cyan-500 text-cyan-700' : 'border-gray-200 text-gray-500'
                } ${!hasFrontCamera ? 'cursor-not-allowed opacity-50' : ''}`}
              >
                Frontal
              </button>
              <label className="font-semibold">Cámara:</label>
              <select
                value={selectedDeviceId ?? ''}
                onChange={(event) => {
                  setSelectedDeviceId(event.target.value);
                  setUseFrontCamera(/front|user|frontal/gi.test(event.target.selectedOptions?.[0]?.text ?? ''));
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
              {supportsTorch && (
                <button
                  type="button"
                  onClick={() => setTorchOn((prev) => !prev)}
                  className={`rounded-lg border px-2 py-1 text-xs font-semibold ${
                    torchOn ? 'border-yellow-400 text-yellow-700' : 'border-gray-200 text-gray-500'
                  }`}
                >
                  Luz
                </button>
              )}
              {!hasMultipleDevices && (
                <span className="text-xs text-gray-400">
                  Solo se detectó una cámara.
                </span>
              )}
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
