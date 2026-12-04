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
  const [activeTab, setActiveTab] = useState<'route' | 'bus'>('route');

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
    <div className="passenger-trip-details">
      <div className="passenger-trip-details__tabs" role="tablist" aria-label="Detalles del viaje">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'route'}
          className={activeTab === 'route' ? 'is-active' : undefined}
          onClick={() => setActiveTab('route')}
        >
          Recorrido
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'bus'}
          className={activeTab === 'bus' ? 'is-active' : undefined}
          onClick={() => setActiveTab('bus')}
        >
          Detalles del bus
        </button>
      </div>
      {activeTab === 'route' ? (
    <div className="passenger-trip-details__body" role="tabpanel">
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
            {point.distanceFromOriginKm !== null &&
              point.distanceFromOriginKm !== undefined && (
                <span className="passenger-trip-row__muted">
                  Km {Number(point.distanceFromOriginKm).toLocaleString('es-EC', {
                    maximumFractionDigits: 2,
                  })}
                </span>
              )}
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
      ) : (
        <div className="passenger-trip-details__bus" role="tabpanel">
          {path.bus ? (
            <>
              {path.bus.photoUrls[0] ? (
                <img
                  className="passenger-trip-details__bus-photo"
                  src={path.bus.photoUrls[0]}
                  alt={`Bus ${path.bus.number}`}
                />
              ) : (
                <div
                  className="passenger-trip-details__bus-placeholder"
                  role="img"
                  aria-label="Bus sin fotografía"
                >
                  <span aria-hidden="true">Bus</span>
                  <small>Sin fotografía registrada</small>
                </div>
              )}
              {path.bus.photoUrls.length > 1 && (
                <div className="passenger-trip-details__bus-gallery" aria-label="Fotos del bus">
                  {path.bus.photoUrls.map((photoUrl, index) => (
                    <img
                      key={photoUrl}
                      src={photoUrl}
                      alt={`Bus ${path.bus?.number}, foto ${index + 1}`}
                    />
                  ))}
                </div>
              )}
              <dl className="passenger-trip-details__bus-data">
                <div><dt>Unidad</dt><dd>Bus {path.bus.number}</dd></div>
                <div><dt>Placa</dt><dd>{path.bus.plate}</dd></div>
                {path.bus.brand && <div><dt>Marca</dt><dd>{path.bus.brand}</dd></div>}
                {path.bus.model && <div><dt>Modelo</dt><dd>{path.bus.model}</dd></div>}
                {path.bus.year && <div><dt>Año</dt><dd>{path.bus.year}</dd></div>}
                {path.bus.origin && (
                  <div>
                    <dt>Origen</dt>
                    <dd>{path.bus.origin === 'nacional' ? 'Nacional' : 'Importado'}</dd>
                  </div>
                )}
                {path.bus.passengerCapacity && (
                  <div><dt>Capacidad</dt><dd>{path.bus.passengerCapacity} pasajeros</dd></div>
                )}
                <div><dt>Pisos</dt><dd>{path.bus.floors}</dd></div>
                <div>
                  <dt>Chasis</dt>
                  <dd>
                    {path.bus.chassisBrand}
                    {path.bus.chassisNumber ? ` · ${path.bus.chassisNumber}` : ''}
                  </dd>
                </div>
                <div><dt>Carrocería</dt><dd>{path.bus.bodyBrand}</dd></div>
              </dl>
            </>
          ) : (
            <p className="passenger-trip-details__message">
              El viaje no tiene un bus asignado o los datos del bus aún no están disponibles.
            </p>
          )}
        </div>
      )}
    </div>
  );
}
