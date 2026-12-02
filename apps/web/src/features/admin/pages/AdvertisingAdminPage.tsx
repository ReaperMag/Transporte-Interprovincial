import { useEffect, useState, type FormEvent } from 'react';
import {
  getAdminAdvertising,
  updateAdminAdvertisingLimit,
  type AdminAdvertisingOverview,
  type AdvertisingFilters,
} from '../services/advertising.service';
import './AdvertisingAdminPage.css';

const noFilters: AdvertisingFilters = {
  cooperativeId: '',
  routeId: '',
  status: '',
  dateFrom: '',
  dateTo: '',
};

function formatDate(value: string | null): string {
  return value
    ? new Intl.DateTimeFormat('es-EC', { dateStyle: 'medium' }).format(new Date(value))
    : '—';
}

function statusName(value: string): string {
  return {
    pending: 'Pendiente',
    active: 'Activa',
    expired: 'Expirada',
    approved: 'Aprobado',
    rejected: 'Rechazado',
  }[value] ?? value;
}

export function AdvertisingAdminPage() {
  const [overview, setOverview] = useState<AdminAdvertisingOverview | null>(null);
  const [filters, setFilters] = useState<AdvertisingFilters>(noFilters);
  const [limitDraft, setLimitDraft] = useState('');
  const [loading, setLoading] = useState(true);
  const [savingLimit, setSavingLimit] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    getAdminAdvertising(noFilters, controller.signal)
      .then((result) => {
        setOverview(result);
        setLimitDraft(String(result.maxSlotsPerCooperative));
      })
      .catch((loadError: unknown) => {
        if (!controller.signal.aborted) {
          setError(loadError instanceof Error ? loadError.message : 'No se pudo cargar el historial.');
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, []);

  async function applyFilters(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setLoading(true);
    try {
      setOverview(await getAdminAdvertising(filters));
    } catch (loadError: unknown) {
      setError(loadError instanceof Error ? loadError.message : 'No se pudo filtrar el historial.');
    } finally {
      setLoading(false);
    }
  }

  async function clearFilters() {
    setFilters(noFilters);
    setError(null);
    setLoading(true);
    try {
      setOverview(await getAdminAdvertising(noFilters));
    } catch (loadError: unknown) {
      setError(loadError instanceof Error ? loadError.message : 'No se pudo cargar el historial.');
    } finally {
      setLoading(false);
    }
  }

  async function saveLimit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setNotice(null);
    setSavingLimit(true);
    try {
      const updated = await updateAdminAdvertisingLimit(Number(limitDraft));
      setOverview(await getAdminAdvertising(filters));
      setLimitDraft(String(updated.maxSlotsPerCooperative));
      setNotice('El límite global de espacios fue actualizado.');
    } catch (saveError: unknown) {
      setError(saveError instanceof Error ? saveError.message : 'No se pudo actualizar el límite.');
    } finally {
      setSavingLimit(false);
    }
  }

  return (
    <section className="advertising-admin" aria-labelledby="advertising-admin-title">
      <header className="advertising-admin__heading">
        <div>
          <p className="advertising-admin__eyebrow">Gestión comercial</p>
          <h1 id="advertising-admin-title">Publicidad y pagos</h1>
          <p>Consulta contrataciones por ruta, revisa los pagos y administra el límite global.</p>
        </div>
      </header>

      {error && <p className="advertising-admin__message advertising-admin__message--error" role="alert">{error}</p>}
      {notice && <p className="advertising-admin__message" role="status">{notice}</p>}
      {overview && (
        <>
          <section className="advertising-admin__metrics" aria-label="Resumen de publicidad">
            <article><span>Publicidad activa</span><strong>{overview.summary.activeAdvertisements}</strong></article>
            <article><span>Publicidad expirada</span><strong>{overview.summary.expiredAdvertisements}</strong></article>
            <article><span>Pagos aprobados</span><strong>{overview.summary.approvedPayments}</strong></article>
            <article><span>Pagos rechazados</span><strong>{overview.summary.rejectedPayments}</strong></article>
          </section>

          <section className="advertising-admin__limit" aria-labelledby="advertising-limit-title">
            <div>
              <h2 id="advertising-limit-title">Límite global de espacios</h2>
              <p>Se aplica a cada cooperativa. No puede reducirse por debajo del uso actual de ninguna de ellas.</p>
            </div>
            <form onSubmit={(event) => void saveLimit(event)}>
              <label htmlFor="advertising-slot-limit">Espacios por cooperativa</label>
              <input
                id="advertising-slot-limit"
                min={1}
                onChange={(event) => setLimitDraft(event.target.value)}
                required
                type="number"
                value={limitDraft}
              />
              <button disabled={savingLimit || !limitDraft} type="submit">{savingLimit ? 'Guardando...' : 'Guardar límite'}</button>
            </form>
          </section>

          <section className="advertising-admin__history" aria-labelledby="advertising-history-admin-title">
            <div className="advertising-admin__section-heading">
              <div><h2 id="advertising-history-admin-title">Historial de contrataciones</h2><p>Los datos de tarjeta no se almacenan ni se muestran.</p></div>
            </div>
            <form className="advertising-admin__filters" onSubmit={(event) => void applyFilters(event)}>
              <label>
                Cooperativa
                <select onChange={(event) => setFilters({ ...filters, cooperativeId: event.target.value })} value={filters.cooperativeId}>
                  <option value="">Todas</option>
                  {overview.cooperatives.map((cooperative) => <option key={cooperative.id} value={cooperative.id}>{cooperative.name}</option>)}
                </select>
              </label>
              <label>
                Ruta
                <select onChange={(event) => setFilters({ ...filters, routeId: event.target.value })} value={filters.routeId}>
                  <option value="">Todas</option>
                  {overview.items.map((item) => (
                    <option key={item.routeId} value={item.routeId}>
                      #{item.routeId} · {item.route.originCity} → {item.route.destinationCity}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Estado
                <select onChange={(event) => setFilters({ ...filters, status: event.target.value })} value={filters.status}>
                  <option value="">Todos</option>
                  <option value="pending">Pendiente</option>
                  <option value="active">Activa</option>
                  <option value="expired">Expirada</option>
                </select>
              </label>
              <label>Desde<input onChange={(event) => setFilters({ ...filters, dateFrom: event.target.value })} type="date" value={filters.dateFrom} /></label>
              <label>Hasta<input onChange={(event) => setFilters({ ...filters, dateTo: event.target.value })} type="date" value={filters.dateTo} /></label>
              <div className="advertising-admin__filter-actions">
                <button disabled={loading} type="submit">Filtrar</button>
                <button className="advertising-admin__secondary-button" disabled={loading} onClick={() => void clearFilters()} type="button">Limpiar</button>
              </div>
            </form>

            {loading ? (
              <p className="advertising-admin__empty" role="status">Cargando contrataciones...</p>
            ) : overview.items.length === 0 ? (
              <p className="advertising-admin__empty">No hay contrataciones para los filtros seleccionados.</p>
            ) : (
              <div className="advertising-admin__table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Cooperativa / ruta</th>
                      <th>Duración</th>
                      <th>Importe</th>
                      <th>Estados</th>
                      <th>Contratación</th>
                      <th>Vigencia</th>
                      <th>Historial de pagos</th>
                    </tr>
                  </thead>
                  <tbody>
                    {overview.items.map((item) => (
                      <tr key={item.id}>
                        <td><strong>{item.cooperativeName}</strong><span>#{item.routeId} · {item.route.originCity} → {item.route.destinationCity}</span></td>
                        <td>{item.durationDays} días</td>
                        <td>${item.totalAmount} USD</td>
                        <td><span className={`advertising-admin__badge advertising-admin__badge--${item.status}`}>{statusName(item.status)}</span><span className={`advertising-admin__badge advertising-admin__badge--${item.payment.status}`}>{statusName(item.payment.status)}</span></td>
                        <td>{formatDate(item.createdAt)}</td>
                        <td>{formatDate(item.startsAt)}<span>hasta {formatDate(item.expiresAt)}</span></td>
                        <td>
                          {item.paymentHistory.length === 0 ? 'Sin intentos' : (
                            <ul>{item.paymentHistory.map((payment) => (
                              <li key={payment.id}>{statusName(payment.status)} · ${payment.amount}<span>{formatDate(payment.attemptedAt)}</span></li>
                            ))}</ul>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </section>
  );
}
