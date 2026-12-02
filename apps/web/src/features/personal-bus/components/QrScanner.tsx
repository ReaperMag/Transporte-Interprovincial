import { useEffect, useRef, useState } from 'react';
import jsQR from 'jsqr';

interface QrScannerProps {
  /** Se llama con el texto del QR leído. */
  onCode: (code: string) => Promise<void>;
  /** Controla si el lector adquiere y mantiene activa la cámara. */
  active: boolean;
  /** Mientras es falso, la cámara sigue activa pero no lee códigos. */
  enabled: boolean;
}

// Evita leer el mismo boleto varias veces seguidas mientras sigue frente a la cámara.
const SAME_CODE_PAUSE_MS = 4000;
const SCAN_INTERVAL_MS = 250;

export function QrScanner({ onCode, active, enabled }: QrScannerProps) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const onCodeRef = useRef(onCode);
  const enabledRef = useRef(enabled);
  const processingRef = useRef(false);
  const lastCodeRef = useRef<{ code: string; at: number } | null>(null);
  const [cameraError, setCameraError] = useState<string | null>(null);

  useEffect(() => {
    onCodeRef.current = onCode;
    enabledRef.current = enabled;
  }, [onCode, enabled]);

  useEffect(() => {
    if (!active) {
      const videoElement = videoRef.current;
      if (videoElement) {
        const stream = videoElement.srcObject as MediaStream | null;
        stream?.getTracks().forEach((track) => track.stop());
        videoElement.srcObject = null;
      }
      return undefined;
    }

    const videoElement = videoRef.current;
    let stream: MediaStream | null = null;
    let timer: number | undefined;
    let cancelled = false;

    if (!navigator.mediaDevices?.getUserMedia) {
      return undefined;
    }

    const scan = async () => {
      try {
        const video = videoRef.current;
        const canvas = canvasRef.current;
        if (
          !cancelled &&
          !processingRef.current &&
          video &&
          canvas &&
          video.readyState === video.HAVE_ENOUGH_DATA &&
          enabledRef.current
        ) {
          canvas.width = video.videoWidth;
          canvas.height = video.videoHeight;
          const context = canvas.getContext('2d', { willReadFrequently: true });
          if (context) {
            context.drawImage(video, 0, 0, canvas.width, canvas.height);
            const image = context.getImageData(0, 0, canvas.width, canvas.height);
            const result = jsQR(image.data, image.width, image.height, {
              inversionAttempts: 'dontInvert',
            });
            const code = result?.data.trim();
            const last = lastCodeRef.current;
            const now = Date.now();
            if (code && !(last && last.code === code && now - last.at < SAME_CODE_PAUSE_MS)) {
              lastCodeRef.current = { code, at: now };
              processingRef.current = true;
              try {
                await onCodeRef.current(code);
              } finally {
                processingRef.current = false;
              }
            }
          }
        }
      } finally {
        if (!cancelled) timer = window.setTimeout(() => void scan(), SCAN_INTERVAL_MS);
      }
    };

    const startCamera = async () => {
      setCameraError(null);
      try {
        const mediaStream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: { ideal: 'environment' } },
          audio: false,
        });
        if (cancelled) {
          mediaStream.getTracks().forEach((track) => track.stop());
          return;
        }
        stream = mediaStream;
        if (!videoElement) {
          mediaStream.getTracks().forEach((track) => track.stop());
          return;
        }
        videoElement.srcObject = mediaStream;
        await videoElement.play();
        if (!cancelled) void scan();
      } catch (error) {
        stream?.getTracks().forEach((track) => track.stop());
        stream = null;
        if (!cancelled) {
          const name = error instanceof DOMException ? error.name : '';
          const message =
            name === 'NotAllowedError' || name === 'SecurityError'
              ? 'No se concedió permiso para usar la cámara. Revisa los permisos del navegador o escribe el código a mano.'
              : name === 'NotFoundError'
                ? 'No se encontró una cámara disponible. Escribe el código del boleto a mano.'
                : name === 'NotReadableError'
                ? 'La cámara no está disponible. Cierra pestañas o aplicaciones que puedan usarla, vuelve a activar el lector y, si persiste, escribe el código a mano.'
                  : 'No se pudo abrir la cámara. Revisa los permisos del navegador o escribe el código a mano.';
          setCameraError(message);
        }
      }
    };

    void startCamera();

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
      stream?.getTracks().forEach((track) => track.stop());
      if (videoElement) videoElement.srcObject = null;
    };
  }, [active]);

  const unsupportedCameraMessage = !navigator.mediaDevices?.getUserMedia
    ? window.isSecureContext
      ? 'Este navegador no permite usar la cámara. Escribe el código del boleto a mano.'
      : 'La cámara requiere una conexión HTTPS. Abre la página de forma segura o escribe el código a mano.'
    : null;

  if (cameraError || unsupportedCameraMessage) {
    return (
      <p className="oficinista-operations__alert" role="alert">
        {cameraError ?? unsupportedCameraMessage}
      </p>
    );
  }

  return (
    <div className="personal-bus__scanner">
      <video ref={videoRef} muted playsInline aria-label="Vista de la cámara para leer el QR" />
      <canvas ref={canvasRef} hidden />
      <span className="personal-bus__scanner-frame" aria-hidden="true" />
    </div>
  );
}
