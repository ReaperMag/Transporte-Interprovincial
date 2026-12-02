import { useEffect, useState, type FormEvent } from 'react';
import {
  getAdminAdvertising,
  updateAdminAdvertisingAssignment,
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

function formatDateTime(value: string | null): string {
  return value
    ? new Intl.DateTimeFormat('es-EC', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value))
    : 'Sin asignación';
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

function assignmentsFor(overview: AdminAdvertisingOverview | null) {
  return Array.isArray(overview?.assignments) ? overview.assignments : [];
}

function assignmentDraftsFor(overview: AdminAdvertisingOverview): Record<number, string> {
  return Object.fromEntries(
    assignmentsFor(overview).map((item) => [item.cooperativeId, String(item.assignedSlots)]),
  );
}

export function AdvertisingAdminPage() {
  const [overview, setOverview] = useState<AdminAdvertisingOverview | null>(null);
  const [filters, setFilters] = useState<AdvertisingFilters>(noFilters);
  const [assignmentDrafts, setAssignmentDrafts] = useState<Record<number, string>>({});
  const [assignmentSearch, setAssignmentSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [savingAssignmentId, setSavingAssignmentId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    getAdminAdvertising(noFilters, controller.signal)
      .then((result) => {
        setOverview(result);
        setAssignmentDrafts(assignmentDraftsFor(result));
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
      const result = await getAdminAdvertising(filters);
      setOverview(result);
      setAssignmentDrafts(assignmentDraftsFor(result));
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
      const result = await getAdminAdvertising(noFilters);
      setOverview(result);
      setAssignmentDrafts(assignmentDraftsFor(result));
    } catch (loadError: unknown) {
      setError(loadError instanceof Error ? loadError.message : 'No se pudo cargar el historial.');
    } finally {
      setLoading(false);
    }
  }

  async function saveAssignment(
    event: FormEvent<HTMLFormElement>,
    cooperativeId: number,
  ) {
    event.preventDefault();
    setError(null);
    setNotice(null);
    const draft = assignmentDrafts[cooperativeId] ?? '';
    const assignedSlots = Number(draft);
    if (!draft.trim() || !Number.isInteger(assignedSlots) || assignedSlots < 0) {
      setError('La asignación debe ser un número entero igual o mayor que cero.');
      return;
    }

    setSavingAssignmentId(cooperativeId);
    try {
      await updateAdminAdvertisingAssignment(cooperativeId, assignedSlots);
      const result = await getAdminAdvertising(filters);
      setOverview(result);
      setAssignmentDrafts(assignmentDraftsFor(result));
      const savedAssignment = assignmentsFor(result).find(
        (item) => item.cooperativeId === cooperativeId,
      );
      setNotice(
        savedAssignment && savedAssignment.occupiedSlots > savedAssignment.assignedSlots
          ? `Asignación actualizada. Se conservan ${savedAssignment.occupiedSlots} publicidades vigentes; no se cancelarán, pero no habrá nuevas activaciones hasta liberar espacios.`
          : 'La asignación de espacios fue actualizada.',
      );
    } catch (saveError: unknown) {
      setError(saveError instanceof Error ? saveError.message : 'No se pudo actualizar la asignación.');
    } finally {
      setSavingAssignmentId(null);
    }
  }

  const hasAssignmentData = Array.isArray(overview?.assignments);
  const matchingAssignments = assignmentsFor(overview).filter((item) =>
    item.cooperativeName.toLocaleLowerCase('es').includes(assignmentSearch.trim().toLocaleLowerCase('es')),
  );

  return (
    <section className="advertising-admin" aria-labelledby="advertising-admin-title">
      <header className="advertising-admin__heading">
        <div>
          <p className="advertising-admin__eyebrow">Gestión comercial</p>
          <h1 id="advertising-admin-title">Publicidad y pagos</h1>
          <p>Consulta contrataciones, revisa pagos y administra espacios por cooperativa.</p>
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

          <section className="advertising-admin__assignments" aria-labelledby="advertising-assignments-title">
            <div className="advertising-admin__section-heading">
              <div>
                <h2 id="advertising-assignments-title">Espacios por cooperativa</h2>
                <p>Una reducción no cancela publicidades activas; bloquea nuevas activaciones hasta liberar espacios.</p>
              </div>
              <label className="advertising-admin__assignment-search">
                Buscar cooperativa
                <input
                  onChange={(event) => setAssignmentSearch(event.target.value)}
                  placeholder="Nombre de la cooperativa"
                  type="search"
                  value={assignmentSearch}
                />
              </label>
            </div>
            {!hasAssignmentData ? (
              <p className="advertising-admin__empty" role="alert">
                La API no devolvió las asignaciones publicitarias. Verifica que esté actualizada y vuelve a cargar.
              </p>
            ) : matchingAssignments.length === 0 ? (
              <p className="advertising-admin__empty">No se encontraron cooperativas.</p>
            ) : (
              <div className="advertising-admin__table-wrap">
                <table className="advertising-admin__assignment-table">
                  <thead>
                    <tr>
                      <th>Cooperativa</th>
                      <th>Asignados</th>
                      <th>Ocupados</th>
                      <th>Disponibles</th>
                      <th>Último cambio</th>
                      <th>Administrador</th>
                      <th>Acción</th>
                    </tr>
                  </thead>
                  <tbody>
                    {matchingAssignments.map((item) => (
                      <tr key={item.cooperativeId}>
                        <td><strong>{item.cooperativeName}</strong></td>
                        <td>
                          <form
                            className="advertising-admin__assignment-form"
                            id={`assignment-${item.cooperativeId}`}
                            onSubmit={(event) => void saveAssignment(event, item.cooperativeId)}
                          >
                            <input
                              aria-label={`Espacios asignados a ${item.cooperativeName}`}
                              min={0}
                              onChange={(event) => setAssignmentDrafts({
                                ...assignmentDrafts,
                                [item.cooperativeId]: event.target.value,
                              })}
                              required
                              step={1}
                              type="number"
                              value={assignmentDrafts[item.cooperativeId] ?? ''}
                            />
                          </form>
                        </td>
                        <td>{item.occupiedSlots}</td>
                        <td>
                          <strong>{item.availableSlots}</strong>
                          {item.occupiedSlots > item.assignedSlots && (
                            <span className="advertising-admin__over-assigned">Sobreasignada</span>
                          )}
                        </td>
                        <td>{formatDateTime(item.updatedAt ?? item.createdAt)}</td>
                        <td>{item.updatedByEmail ?? 'Sin registro'}</td>
                        <td>
                          <button
                            disabled={savingAssignmentId !== null || !assignmentDrafts[item.cooperativeId]?.trim()}
                            form={`assignment-${item.cooperativeId}`}
                            type="submit"
                          >
                            {savingAssignmentId === item.cooperativeId ? 'Guardando...' : 'Guardar'}
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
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
