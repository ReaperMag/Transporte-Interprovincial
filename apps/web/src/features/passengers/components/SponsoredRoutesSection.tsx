import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  getActiveSponsoredRoutes,
  type ActiveSponsoredRoute,
} from '../services/advertising.service';
import './SponsoredRoutesSection.css';

export function SponsoredRoutesSection() {
  const [routes, setRoutes] = useState<ActiveSponsoredRoute[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    let timer: number | undefined;
    let refreshDelayMs = 30_000;

    async function refreshSponsoredRoutes() {
      try {
        const result = await getActiveSponsoredRoutes();
        if (active) {
          setRoutes(result.items);
          setError(null);
          refreshDelayMs = result.rotationIntervalSeconds * 1000;
          const nearestExpiration = Math.min(
            ...result.items
              .map((item) => Date.parse(item.expiresAt) - Date.now())
              .filter((delay) => Number.isFinite(delay) && delay > 0),
          );
          if (Number.isFinite(nearestExpiration)) {
            refreshDelayMs = Math.min(refreshDelayMs, Math.max(1000, nearestExpiration));
          }
        }
      } catch (requestError: unknown) {
        if (active) {
          setRoutes([]);
          setError(
            requestError instanceof Error
              ? requestError.message
              : 'No se pudieron cargar las rutas destacadas.',
          );
        }
      } finally {
        if (active) {
          setLoading(false);
          timer = window.setTimeout(() => void refreshSponsoredRoutes(), refreshDelayMs);
        }
      }
    }

    timer = window.setTimeout(() => void refreshSponsoredRoutes(), 0);
    return () => {
      active = false;
      if (timer !== undefined) window.clearTimeout(timer);
    };
  }, []);

  return (
    <section className="sponsored-routes" aria-labelledby="sponsored-routes-title">
      <header className="sponsored-routes__heading">
        <p className="sponsored-routes__eyebrow">Descubre nuevos destinos</p>
        <h2 id="sponsored-routes-title">Rutas destacadas</h2>
        <p>Encuentra una salida con las cooperativas que promocionan sus rutas.</p>
      </header>

      {loading ? (
        <p className="sponsored-routes__status" role="status">
          Cargando rutas destacadas...
        </p>
      ) : error ? (
        <p className="sponsored-routes__status sponsored-routes__status--error" role="alert">
          {error}
        </p>
      ) : routes.length === 0 ? (
        <p className="sponsored-routes__status" role="status">
          No hay rutas destacadas disponibles por el momento.
        </p>
      ) : (
        <div className="sponsored-routes__grid">
          {routes.map((sponsoredRoute) => (
            <article className="sponsored-routes__card" key={sponsoredRoute.id}>
              <span className="sponsored-routes__tag">Publicidad · Ruta patrocinada</span>
              <p className="sponsored-routes__cooperative">{sponsoredRoute.cooperativeName}</p>
              <div className="sponsored-routes__route">
                <span>{sponsoredRoute.route.originCity}</span>
                <span className="sponsored-routes__route-arrow" aria-hidden="true">
                  →
                </span>
                <span>{sponsoredRoute.route.destinationCity}</span>
              </div>
              <Link
                className="sponsored-routes__button"
                to={`/?route_id=${sponsoredRoute.routeId}#buscar`}
              >
                Consultar viajes
              </Link>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
