import { lazy, Suspense, useEffect, useState } from 'react';
import { getTripRoutePath, type TripRoutePath } from '../services/trip.service';
import { formatDuration, hasCoordinates } from './tripFormat';

// Leaflet pesa bastante: solo se descarga cuando alguien abre «Ver más».
const TripRouteMap = lazy(() => import('./TripRouteMap'));

const KIND_LABEL = { origin: 'Salida', stop: 'Parada', destination: 'Llegada' } as const;

/** Detalle de un viaje: mapa del recorrido y lista de sus paradas. */
export function TripRouteDetails({ tripId, isPublic }: { tripId: number; isPublic: boolean }) {
  const [path, setPath] = useState<TripRoutePath | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    getTripRoutePath(tripId, isPublic)
      .then((result) => !cancelled && setPath(result))
      .catch((reason: unknown) => {
        if (!cancelled) {
          setError(reason instanceof Error ? reason.message : 'No se pudo cargar el recorrido.');
        }
      });
    return () => {
      cancelled = true;
    };
  }, [tripId, isPublic]);

  if (error)
    return (
      <p className="passenger-trip-details__message" role="alert">
        {error}
      </p>
    );
  if (!path) return <p className="passenger-trip-details__message">Cargando recorrido…</p>;

  const mappable = path.points.filter(hasCoordinates);
  const missing = path.points.filter((point) => !hasCoordinates(point));

  return (
    <div className="passenger-trip-details__body">
      {mappable.length >= 2 ? (
        <Suspense fallback={<p className="passenger-trip-details__message">Cargando mapa…</p>}>
          <TripRouteMap points={mappable} segments={path.segments} />
        </Suspense>
      ) : (
        <p className="passenger-trip-details__message">
          No hay coordenadas suficientes para mostrar el mapa de esta ruta.
        </p>
      )}
      <ol className="passenger-trip-details__stops">
        {path.points.map((point) => (
          <li key={point.cityId} className={`passenger-trip-details__stop--${point.kind}`}>
            <span className="passenger-trip-details__stop-kind">{KIND_LABEL[point.kind]}</span>
            <strong>{point.name}</strong>
            {point.minutesFromOrigin !== null && point.kind !== 'origin' && (
              <span className="passenger-trip-row__muted">
                a {formatDuration(point.minutesFromOrigin)} de la salida
              </span>
            )}
          </li>
        ))}
      </ol>
      {mappable.length >= 2 && missing.length > 0 && (
        <p className="passenger-trip-details__note">
          No se muestra en el mapa: {missing.map((point) => point.name).join(', ')}.
        </p>
      )}
      <p className="passenger-trip-details__note">
        {path.segments.length > 0 && path.segments.every((segment) => segment.isRoad)
          ? 'El trazo sigue la carretera y es aproximado.'
          : 'Algunos tramos se muestran en línea recta porque no se pudo calcular la carretera.'}
      </p>
    </div>
  );
}
