import React, { useRef, useState, useEffect } from 'react';
import {
  BarcodeFormat,
  DecodeHintType,
  NotFoundException,
} from '@zxing/library';

import { BrowserMultiFormatReader } from '@zxing/browser';

interface MobileBarcodeScannerProps {
  onScan: (code: string) => void;
  onError?: (error: string) => void;
  continuousMode?: boolean;
}

const MobileBarcodeScanner: React.FC<MobileBarcodeScannerProps> = ({
  onScan,
  onError,
  continuousMode = false,
}) => {
  const videoRef = useRef<HTMLVideoElement>(null);
  const [detectedCode, setDetectedCode] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const readerRef = useRef<BrowserMultiFormatReader | null>(null);
  const controlsRef = useRef<any>(null); // tipo real: Resetable o similar
  const hasScannedRef = useRef(false);

  useEffect(() => {
    startScanner();
    return () => stopScanner();
  }, []);

  const checkVideoInputAvailability = async (): Promise<boolean> => {
    if (typeof navigator === 'undefined' || !navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) {
      return false;
    }

    try {
      const devices = await navigator.mediaDevices.enumerateDevices();
      return devices.some((device) => device.kind === 'videoinput');
    } catch (error) {
      console.warn('No se pudieron enumerar los dispositivos de video:', error);
      return false;
    }
  };

  const startScanner = async () => {
    if (!videoRef.current) return;

    const hasVideoInput = await checkVideoInputAvailability();
    if (!hasVideoInput) {
      const message = 'No se encontró cámara trasera.';
      setErrorMsg(message);
      onError?.(message);
      return;
    }

    try {
      setErrorMsg(null);
      hasScannedRef.current = false;

      const hints = new Map<DecodeHintType, any>();
      hints.set(DecodeHintType.TRY_HARDER, true);
      hints.set(DecodeHintType.POSSIBLE_FORMATS, [
        BarcodeFormat.CODE_128,
        BarcodeFormat.CODE_39,
        BarcodeFormat.CODE_93,
        BarcodeFormat.EAN_13,
        BarcodeFormat.EAN_8,
        BarcodeFormat.UPC_A,
        BarcodeFormat.UPC_E,
        BarcodeFormat.ITF,
      ]);

      const reader = new BrowserMultiFormatReader(hints, { delayBetweenScanAttempts: 300 }); // tiempo entre intentos
      readerRef.current = reader;

      const constraints: MediaStreamConstraints = {
        video: {
          facingMode: { ideal: 'environment' },
          width: { ideal: 1920 },
          height: { ideal: 1080 },
          frameRate: { ideal: 30 },
        },
      };

      controlsRef.current = await reader.decodeFromConstraints(
        constraints,
        videoRef.current,
        (result, error) => {
          if (result) {
            const code = result.getText().trim();
            console.log('Código detectado:', code, 'Formato:', result.getBarcodeFormat());

            setDetectedCode(code);

            if (!continuousMode) {
              hasScannedRef.current = true;
              vibrate();

              // Pequeño delay para feedback visual
              setTimeout(() => {
                onScan(code);
                stopScanner();
              }, 600);
            } else {
              onScan(code);
              // Evitar spam en modo continuo
              setTimeout(() => setDetectedCode(null), 1200);
            }
          }

          // No mostramos NotFoundException (es normal mientras busca)
          if (error && !(error instanceof NotFoundException)) {
            console.warn('Error de ZXing:', error);
          }
        }
      );
    } catch (err: any) {
      console.error('Error iniciando cámara/escaner:', err);
      let msg = 'No se pudo iniciar la cámara';

      if (err.name === 'NotAllowedError') {
        msg = 'Permiso de cámara denegado. Habilítalo en ajustes.';
      } else if (err.name === 'NotFoundError') {
        msg = 'No se encontró cámara trasera.';
      } else if (err.name === 'NotReadableError') {
        msg = 'La cámara está en uso por otra app.';
      }

      setErrorMsg(msg);
      onError?.(msg);
    }
  };

  const stopScanner = () => {
    if (controlsRef.current) {
      try {
        controlsRef.current.stop?.();
        controlsRef.current.reset?.();
      } catch {}
      controlsRef.current = null;
    }

    if (readerRef.current) {
      readerRef.current = null;
    }

    if (videoRef.current?.srcObject) {
      const stream = videoRef.current.srcObject as MediaStream;
      stream.getTracks().forEach((t) => t.stop());
      videoRef.current.srcObject = null;
    }
  };

  const vibrate = () => {
    if ('vibrate' in navigator) navigator.vibrate([80, 40, 80]);
  };

  return (
    <div className="fixed inset-0 bg-black z-50 overflow-hidden">
      <video
        ref={videoRef}
        className="absolute inset-0 w-full h-full object-cover"
        playsInline
        muted
        autoPlay
      />

      {/* Overlay */}
      <div className="absolute inset-0 bg-black/40 pointer-events-none">
        <div className="absolute inset-0 flex items-center justify-center p-8">
          <div className="relative w-full max-w-xs aspect-[4/3] border-4 border-white/70 rounded-2xl">
            <div
              className="absolute w-full h-1 bg-red-500 shadow-[0_0_16px_#ef4444] left-0"
              style={{ animation: 'scan 2.4s ease-in-out infinite' }}
            />
          </div>
        </div>

        <div className="absolute top-6 left-0 right-0 text-center px-5">
          <div className="inline-block bg-black/70 backdrop-blur-md px-6 py-4 rounded-2xl">
            <p className="text-white text-xl font-medium">
              {detectedCode ? '✓ Detectado' : 'Apunta al código...'}
            </p>
            {detectedCode && (
              <p className="text-green-300 text-2xl font-mono mt-2 break-all">
                {detectedCode}
              </p>
            )}
          </div>
        </div>

        {errorMsg && (
          <div className="absolute bottom-10 left-4 right-4">
            <div className="bg-red-600/90 backdrop-blur-md p-4 rounded-xl text-white text-center">
              {errorMsg}
            </div>
          </div>
        )}
      </div>

      <style>{`
        @keyframes scan {
          0%, 100% { transform: translateY(-100%); }
          50%      { transform: translateY(400%); }
        }
      `}</style>
    </div>
  );
};

export default MobileBarcodeScanner;
