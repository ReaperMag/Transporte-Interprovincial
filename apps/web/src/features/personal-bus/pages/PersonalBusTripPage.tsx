import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type FormEvent,
} from 'react';
import { Link, useParams } from 'react-router-dom';
import { BoardingAlert } from '../components/BoardingAlert';
import { OnboardSalePanel } from '../components/OnboardSalePanel';
import { ProblemForm } from '../components/ProblemForm';
import { QrScanner } from '../components/QrScanner';
import {
  confirmCategory,
  finishTrip,
  getMyTrip,
  rejectCategory,
  registerNextStopArrival,
  startStopBoarding,
  finishStopBoarding,
  startBoarding,
  startTrip,
  validateTicket,
} from '../services/personalBus.service';
import type { TripDetail, TripPassenger, TripProblem } from '../types/personalBus.types';
import {
  CATEGORY_LABELS,
  TICKET_STATUS_LABELS,
  TRIP_STATUS_LABELS,
  formatDateTime,
} from '../utils/format';
import '../../oficinista/pages/OficinistaOperationsPage.css';
import './PersonalBusPages.css';
import { TripRouteProgress } from '../components/TripRouteProgress';

type ScanResult =
  | { kind: 'boarded' | 'check'; passenger: TripPassenger; message: string }
  | { kind: 'rejected'; passenger: TripPassenger }
  | { kind: 'error'; message: string };

type WorkspaceTab = 'journey' | 'sales' | 'problems' | 'passengers';

const WORKSPACE_TABS: { id: WorkspaceTab; label: string }[] = [
  { id: 'journey', label: 'Avance y abordaje' },
  { id: 'sales', label: 'Venta a bordo' },
  { id: 'problems', label: 'Problemas' },
  { id: 'passengers', label: 'Pasajeros' },
];

function errorMessage(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback;
}

export function PersonalBusTripPage() {
  const tripId = Number(useParams().tripId);
  const [trip, setTrip] = useState<TripDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const busyRef = useRef(false);
  const [error, setError] = useState<string | null>(null);
  const [scanResult, setScanResult] = useState<ScanResult | null>(null);
  const [manualCode, setManualCode] = useState('');
  const [confirmingFinish, setConfirmingFinish] = useState(false);
  const [showProblemForm, setShowProblemForm] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [workspaceTab, setWorkspaceTab] = useState<WorkspaceTab>('journey');
  const [stopError, setStopError] = useState<string | null>(null);
  const [scannerEnabled, setScannerEnabled] = useState(false);

  useEffect(() => {
    let active = true;
    getMyTrip(tripId)
      .then((result) => {
        if (active) setTrip(result);
      })
      .catch((loadError: unknown) => {
        if (active) setError(errorMessage(loadError, 'No fue posible cargar el viaje.'));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [tripId]);

  const refresh = useCallback(async () => {
    setTrip(await getMyTrip(tripId));
  }, [tripId]);

  const beginBusy = useCallback(() => {
    if (busyRef.current) return false;
    busyRef.current = true;
    setBusy(true);
    return true;
  }, []);

  const endBusy = useCallback(() => {
    busyRef.current = false;
    setBusy(false);
  }, []);

  const runAction = async (action: () => Promise<TripDetail>) => {
    if (!beginBusy()) return;
    setError(null);
    setNotice(null);
    try {
      setTrip(await action());
      setScanResult(null);
    } catch (actionError) {
      setError(errorMessage(actionError, 'No fue posible completar la acción.'));
    } finally {
      endBusy();
      setConfirmingFinish(false);
    }
  };

  const handleCode = useCallback(
    async (code: string) => {
      if (!beginBusy()) return;
      setScanResult(null);
      setError(null);
      try {
        const result = await validateTicket(tripId, code);
        setScanResult({
          kind: result.result === 'boarded' ? 'boarded' : 'check',
          passenger: result.passenger,
          message: result.message,
        });
        try {
          await refresh();
        } catch (refreshError) {
          setError(
            errorMessage(refreshError, 'El boleto se validó, pero no se pudo actualizar la lista.'),
          );
        }
      } catch (scanError) {
        setScanResult({ kind: 'error', message: errorMessage(scanError, 'Boleto no válido.') });
      } finally {
        endBusy();
      }
    },
    [tripId, refresh, beginBusy, endBusy],
  );

  const handleManualCode = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const code = manualCode.trim();
    if (!code) return;
    setManualCode('');
    void handleCode(code);
  };

  const handleCategory = async (passenger: TripPassenger, accepted: boolean) => {
    if (!beginBusy()) return;
    setError(null);
    try {
      const updated = accepted
        ? await confirmCategory(tripId, passenger.ticketId)
        : await rejectCategory(tripId, passenger.ticketId);
      setScanResult(
        accepted
          ? {
              kind: 'boarded',
              passenger: updated,
              message: 'Categoría confirmada. Boleto válido.',
            }
          : { kind: 'rejected', passenger: updated },
      );
      try {
        await refresh();
      } catch (refreshError) {
        setError(
          errorMessage(
            refreshError,
            'La categoría se procesó, pero no se pudo actualizar la lista.',
          ),
        );
      }
    } catch (categoryError) {
      setScanResult({
        kind: 'error',
        message: errorMessage(categoryError, 'No fue posible registrar la verificación.'),
      });
    } finally {
      endBusy();
    }
  };

  const handleStopArrival = async (stopOrder: number) => {
    if (!beginBusy()) return;
    setStopError(null);
    try {
      setTrip(await registerNextStopArrival(tripId, stopOrder));
    } catch (arrivalError) {
      setStopError(errorMessage(arrivalError, 'No fue posible registrar la llegada a la parada.'));
    } finally {
      endBusy();
    }
  };

  const handleStartStopBoarding = async (stopOrder: number) => {
    if (!beginBusy()) return;
    setStopError(null);
    setScannerEnabled(false);
    try {
      setTrip(await startStopBoarding(tripId, stopOrder));
      setNotice('Abordaje iniciado en esta parada. Activa la cámara para validar boletos.');
    } catch (boardingError) {
      setStopError(
        errorMessage(boardingError, 'No fue posible iniciar el abordaje en la parada.'),
      );
    } finally {
      endBusy();
    }
  };

  const handleFinishStopBoarding = async (stopOrder: number) => {
    if (!beginBusy()) return;
    setStopError(null);
    setScannerEnabled(false);
    try {
      setTrip(await finishStopBoarding(tripId, stopOrder));
      setNotice('Abordaje finalizado en esta parada.');
    } catch (boardingError) {
      setStopError(
        errorMessage(boardingError, 'No fue posible finalizar el abordaje en la parada.'),
      );
    } finally {
      endBusy();
    }
  };


  const handleProblemReported = (problem: TripProblem) => {
    setShowProblemForm(false);
    setNotice('Problema enviado. La oficina recibió el aviso.');
    setTrip((current) =>
      current ? { ...current, problems: [...current.problems, problem] } : current,
    );
  };

  if (loading) return <p role="status">Cargando viaje...</p>;
  if (!trip) {
    return (
      <section className="oficinista-operations personal-bus">
        <p className="oficinista-operations__alert" role="alert">
          {error ?? 'Viaje no encontrado.'}
        </p>
        <Link to="/personal-bus/viajes">Volver a mis viajes</Link>
      </section>
    );
  }

  const boarded = trip.passengers.filter((passenger) => passenger.status === 'used').length;
  const usesWorkspaceTabs = trip.status === 'in_progress';
  const activeStopBoarding = trip.stops.find(
    (stop) => stop.boardingStartedAt && !stop.boardingFinishedAt,
  );

  return (
    <section className="oficinista-operations personal-bus">
      <header className="oficinista-operations__header">
        <p className="oficinista-operations__eyebrow">
          <Link to="/personal-bus/viajes">Mis viajes</Link> / Viaje #{trip.id}
        </p>
        <h1>
          {trip.originCityName} - {trip.destinationCityName}
        </h1>
        <p>
          Salida {formatDateTime(trip.departureAt)} · Bus {trip.busNumber} ·{' '}
          <span className={`personal-bus__status personal-bus__status--${trip.status}`}>
            {TRIP_STATUS_LABELS[trip.status]}
          </span>
        </p>
      </header>

      {trip.status === 'in_progress' && trip.stops.length > 0 && (
        <TripRouteProgress
          originCityName={trip.originCityName}
          destinationCityName={trip.destinationCityName}
          stops={trip.stops}
        />
      )}

      {usesWorkspaceTabs && (
        <nav
          className="personal-bus__workspace-tabs"
          aria-label="Operaciones del viaje"
          role="tablist"
        >
          {WORKSPACE_TABS.map((tab) => (
            <button
              key={tab.id}
              id={`trip-tab-${tab.id}`}
              type="button"
              role="tab"
              aria-controls={`trip-panel-${tab.id}`}
              aria-selected={workspaceTab === tab.id}
              className={workspaceTab === tab.id ? 'is-active' : undefined}
              onClick={() => {
                setScannerEnabled(false);
                setWorkspaceTab(tab.id);
              }}
            >
              {tab.label}
              {tab.id === 'problems' && trip.problems.length > 0 && (
                <span className="personal-bus__tab-count">{trip.problems.length}</span>
              )}
            </button>
          ))}
        </nav>
      )}

      {error && (
        <p className="oficinista-operations__alert" role="alert">
          {error}
        </p>
      )}

      {notice && (
        <p className="oficinista-operations__notice" role="status">
          {notice}
        </p>
      )}

      {workspaceTab === 'journey' && (
      <div id="trip-panel-journey" role="tabpanel" aria-labelledby="trip-tab-journey">
        {trip.status === 'scheduled' && (
          <section className="oficinista-operations__card">
            <h2>Abordaje</h2>
            <p>
              El abordaje se puede iniciar desde 30 minutos antes de la salida. Al iniciarlo se
              cierra la venta en línea y en oficina.
            </p>
            <div className="oficinista-operations__actions">
              <button
                type="button"
                className="oficinista-operations__button"
                disabled={busy}
                onClick={() => void runAction(() => startBoarding(trip.id))}
              >
                Iniciar abordaje
              </button>
            </div>
          </section>
        )}

        {trip.status === 'boarding' && (
          <section className="oficinista-operations__card">
            <div className="oficinista-operations__card-heading">
              <div>
                <h2>Validar boletos</h2>
                <p>
                  {boarded} de {trip.passengers.length} pasajeros abordaron
                </p>
              </div>
            </div>

            {scanResult && (
              <ScanResultBox result={scanResult} busy={busy} onCategory={handleCategory} />
            )}

            <div className="oficinista-operations__actions">
              <button
                type="button"
                className={
                  scannerEnabled
                    ? 'oficinista-operations__button--secondary'
                    : 'oficinista-operations__button'
                }
                disabled={busy}
                onClick={() => setScannerEnabled((current) => !current)}
              >
                {scannerEnabled ? 'Desactivar cámara' : 'Activar cámara'}
              </button>
            </div>

            {scannerEnabled && (
              <QrScanner
                onCode={handleCode}
                active={workspaceTab === 'journey'}
                enabled={!busy && scanResult?.kind !== 'check'}
              />
            )}

            <form className="personal-bus__manual" onSubmit={handleManualCode}>
              <label htmlFor="manual-code">Código del boleto</label>
              <div>
                <input
                  id="manual-code"
                  value={manualCode}
                  onChange={(event) => setManualCode(event.target.value)}
                  placeholder="Escribe el código si la cámara no lo lee"
                  autoComplete="off"
                  disabled={busy || scanResult?.kind === 'check'}
                />
                <button
                  type="submit"
                  className="oficinista-operations__button"
                  disabled={busy || scanResult?.kind === 'check'}
                >
                  Validar
                </button>
              </div>
            </form>

            <div className="oficinista-operations__actions">
              <button
                type="button"
                className="oficinista-operations__button"
                disabled={busy || scanResult?.kind === 'check'}
                onClick={() => void runAction(() => startTrip(trip.id))}
              >
                Iniciar viaje
              </button>
            </div>
          </section>
        )}

        {trip.status === 'in_progress' && (
          <section className="oficinista-operations__card">
            <h2>Viaje en curso</h2>
            <p>Salida real: {formatDateTime(trip.startedAt)}</p>
            {activeStopBoarding && (
              <p className="oficinista-operations__notice" role="status">
                Hay un abordaje activo en {activeStopBoarding.cityName}. Finalízalo antes de cerrar el viaje.
              </p>
            )}
            <div className="oficinista-operations__actions">
              {confirmingFinish ? (
                <>
                  <span>¿Ya llegaron al destino?</span>
                  <button
                    type="button"
                    className="oficinista-operations__button"
                    disabled={busy || Boolean(activeStopBoarding)}
                    onClick={() => void runAction(() => finishTrip(trip.id))}
                  >
                    Sí, finalizar
                  </button>
                  <button
                    type="button"
                    className="oficinista-operations__button--secondary"
                    onClick={() => setConfirmingFinish(false)}
                  >
                    Cancelar
                  </button>
                </>
              ) : (
                <button
                  type="button"
                  className="oficinista-operations__button"
                  disabled={Boolean(activeStopBoarding)}
                  onClick={() => setConfirmingFinish(true)}
                >
                  Finalizar viaje
                </button>
              )}
            </div>
          </section>
        )}

        {trip.status === 'finished' && (
          <section className="oficinista-operations__card">
            <h2>Viaje finalizado</h2>
            <p>Llegada: {formatDateTime(trip.finishedAt)}</p>
          </section>
        )}
      {workspaceTab === 'journey' && (
      <section
        id="trip-panel-journey"
        role="tabpanel"
        aria-labelledby="trip-tab-journey"
        className="oficinista-operations__card personal-bus__stops"
      >
        <h2>Paradas intermedias</h2>
        <p>
          El recorrido y su orden los define la cooperativa. Solo puedes registrar la siguiente.
        </p>
        {stopError && (
          <p className="oficinista-operations__alert" role="alert">
            {stopError}
          </p>
        )}
        {trip.stops.length === 0 ? (
          <p className="oficinista-operations__empty">
            Este viaje no tiene paradas intermedias configuradas.
          </p>
        ) : (
          <>
            <ol className="personal-bus__stop-list">
              {trip.stops.map((stop) => (
                <li
                  key={stop.stopOrder}
                  className={
                    stop.isNext
                      ? 'personal-bus__stop personal-bus__stop--next'
                      : 'personal-bus__stop'
                  }
                >
                  <span className="personal-bus__stop-order">{stop.stopOrder}</span>
                  <div>
                    <strong>{stop.cityName}</strong>
                    <p>
                      {stop.arrivalAt
                        ? `Llegada: ${formatDateTime(stop.arrivalAt)}`
                        : stop.isNext
                          ? 'Siguiente parada pendiente'
                          : 'Pendiente'}
                    </p>
                    {stop.arrivedByName && <small>Registrada por {stop.arrivedByName}</small>}
                  </div>
                  <span
                    className={`personal-bus__status ${stop.arrivalAt ? 'personal-bus__status--arrived' : 'personal-bus__status--pending'}`}
                  >
                    {stop.arrivalAt
                      ? 'Llegada registrada'
                      : stop.isNext
                        ? 'Siguiente'
                        : 'Pendiente'}
                  </span>
                  {stop.arrivalAt && !stop.boardingFinishedAt && (
                    <div className="personal-bus__stop-actions">
                      {!stop.boardingStartedAt ? (
                        <button
                          type="button"
                          className="oficinista-operations__button"
                          disabled={busy}
                          onClick={() => void handleStartStopBoarding(stop.stopOrder)}
                        >
                          Iniciar abordaje
                        </button>
                      ) : (
                        <>
                          <button
                            type="button"
                            className={
                              scannerEnabled
                                ? 'oficinista-operations__button--secondary'
                                : 'oficinista-operations__button'
                            }
                            disabled={busy}
                            onClick={() => setScannerEnabled((current) => !current)}
                          >
                            {scannerEnabled ? 'Desactivar cámara' : 'Activar cámara'}
                          </button>
                          {scannerEnabled && (
                            <QrScanner
                              onCode={handleCode}
                              active={workspaceTab === 'journey'}
                              enabled={!busy && scanResult?.kind !== 'check'}
                            />
                          )}
                          <form className="personal-bus__manual" onSubmit={handleManualCode}>
                            <label htmlFor={`manual-code-stop-${stop.stopOrder}`}>
                              Código del boleto
                            </label>
                            <div>
                              <input
                                id={`manual-code-stop-${stop.stopOrder}`}
                                value={manualCode}
                                onChange={(event) => setManualCode(event.target.value)}
                                placeholder="Escribe el código si la cámara no lo lee"
                                autoComplete="off"
                                disabled={busy || scanResult?.kind === 'check'}
                              />
                              <button
                                type="submit"
                                className="oficinista-operations__button"
                                disabled={busy || scanResult?.kind === 'check'}
                              >
                                Validar
                              </button>
                            </div>
                          </form>
                          <button
                            type="button"
                            className="oficinista-operations__button--secondary"
                            disabled={busy}
                            onClick={() => void handleFinishStopBoarding(stop.stopOrder)}
                          >
                            Finalizar abordaje
                          </button>
                        </>
                      )}
                    </div>
                  )}
                </li>
              ))}
            </ol>
            {trip.status === 'in_progress' && trip.stops.some((stop) => stop.isNext) && (
              <div className="oficinista-operations__actions">
                <button
                  type="button"
                  className="oficinista-operations__button"
                  disabled={busy}
                  onClick={() => {
                    const nextStop = trip.stops.find((stop) => stop.isNext);
                    if (nextStop) void handleStopArrival(nextStop.stopOrder);
                  }}
                >
                  {busy ? 'Registrando llegada...' : 'Registrar llegada a siguiente parada'}
                </button>
              </div>
            )}
            {trip.status === 'in_progress' && !trip.stops.some((stop) => stop.isNext) && (
              <p className="oficinista-operations__notice" role="status">
                Todas las llegadas a las paradas intermedias ya están registradas.
              </p>
            )}
            {(trip.status === 'scheduled' || trip.status === 'boarding') && (
              <p className="oficinista-operations__empty">
                El registro de llegadas se habilitará cuando el viaje esté en curso.
              </p>
            )}
            {trip.status === 'finished' && (
              <p className="oficinista-operations__empty">
                El viaje ya finalizó; las llegadas pendientes no pueden registrarse.
              </p>
            )}
            {trip.status === 'cancelled' && (
              <p className="oficinista-operations__empty">
                No se pueden registrar llegadas en un viaje cancelado.
              </p>
            )}
          </>
        )}
      </section>
      )}
      </div>
      )}

      {trip.status === 'boarding' && trip.boardingStartedAt && workspaceTab === 'journey' && (
        <BoardingAlert
          boardingStartedAt={trip.boardingStartedAt}
          busy={busy || scanResult?.kind === 'check'}
          onStartTrip={() => void runAction(() => startTrip(trip.id))}
          onReportProblem={() => {
            setShowProblemForm(true);
            window.setTimeout(
              () =>
                document
                  .getElementById('trip-problems')
                  ?.scrollIntoView({ behavior: 'smooth', block: 'start' }),
              0,
            );
          }}
        />
      )}

      {trip.status === 'in_progress' && workspaceTab === 'sales' && (
        <section
          className="oficinista-operations__card"
          id="trip-panel-sales"
          role="tabpanel"
          aria-labelledby="trip-tab-sales"
        >
          <h2>Venta a bordo</h2>
          <p>Solo en efectivo, en los asientos libres del tramo.</p>
          <OnboardSalePanel tripId={trip.id} />
        </section>
      )}

      {trip.status !== 'scheduled' && trip.status !== 'cancelled' && (
        <div className="oficinista-operations__actions">
          <Link
            className="oficinista-operations__button--secondary"
            to={`/personal-bus/viajes/${trip.id}/reporte`}
          >
            Ver reporte del viaje
          </Link>
        </div>
      )}

      {trip.status !== 'finished' &&
        trip.status !== 'cancelled' &&
        workspaceTab === 'problems' && (
          <section
            className="oficinista-operations__card"
            id={usesWorkspaceTabs ? 'trip-panel-problems' : 'trip-problems'}
            role={usesWorkspaceTabs ? 'tabpanel' : undefined}
            aria-labelledby={usesWorkspaceTabs ? 'trip-tab-problems' : undefined}
          >
            <div className="oficinista-operations__card-heading">
              <div>
                <h2>Problemas del viaje</h2>
                <p>La oficina recibe un aviso con cada problema que reportes.</p>
              </div>
              {!showProblemForm && (
                <button
                  type="button"
                  className="oficinista-operations__button--secondary"
                  onClick={() => setShowProblemForm(true)}
                >
                  Reportar un problema
                </button>
              )}
            </div>
            {showProblemForm && (
              <ProblemForm
                tripId={trip.id}
                onReported={handleProblemReported}
                onCancel={() => setShowProblemForm(false)}
              />
            )}
            {trip.problems.length > 0 && (
              <ul className="personal-bus__problems">
                {trip.problems.map((problem) => (
                  <li key={problem.id}>
                    {problem.comment}
                    <small>
                      {formatDateTime(problem.reportedAt)} ·{' '}
                      {problem.resolvedAt ? 'Atendido por la oficina' : 'Pendiente en la oficina'}
                    </small>
                  </li>
                ))}
              </ul>
            )}
            {trip.problems.length === 0 && !showProblemForm && (
              <p className="oficinista-operations__empty">No hay problemas registrados en este viaje.</p>
            )}
          </section>
        )}

      {workspaceTab === 'passengers' && (
        <section
          className="oficinista-operations__card"
          id={usesWorkspaceTabs ? 'trip-panel-passengers' : undefined}
          role={usesWorkspaceTabs ? 'tabpanel' : undefined}
          aria-labelledby={usesWorkspaceTabs ? 'trip-tab-passengers' : undefined}
        >
          <h2>Pasajeros</h2>
          {trip.passengers.length === 0 ? (
            <p className="oficinista-operations__empty">Este viaje no tiene boletos vendidos.</p>
          ) : (
            <ul className="personal-bus__passengers">
              {trip.passengers.map((passenger) => (
                <li key={passenger.ticketId}>
                  <strong>Asiento {passenger.seatNumber}</strong>
                  <span>
                    {passenger.passengerName} · {CATEGORY_LABELS[passenger.passengerCategory]}
                  </span>
                  <span
                    className={`personal-bus__status personal-bus__status--${passenger.status}`}
                  >
                    {TICKET_STATUS_LABELS[passenger.status]}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </section>
  );
}

interface ScanResultBoxProps {
  result: ScanResult;
  busy: boolean;
  onCategory: (passenger: TripPassenger, accepted: boolean) => Promise<void>;
}

function ScanResultBox({ result, busy, onCategory }: ScanResultBoxProps) {
  if (result.kind === 'error') {
    return (
      <div className="personal-bus__result personal-bus__result--error" role="alert">
        <strong>No puede subir</strong>
        <p>{result.message}</p>
      </div>
    );
  }

  const { passenger } = result;
  const summary = `Asiento ${passenger.seatNumber} · ${passenger.passengerName} · ${passenger.originCityName} - ${passenger.destinationCityName}`;

  if (result.kind === 'check') {
    return (
      <div className="personal-bus__result personal-bus__result--check" role="status">
        <strong>Verifica la cédula o el carné</strong>
        <p>{summary}</p>
        <p>Categoría: {CATEGORY_LABELS[passenger.passengerCategory]}</p>
        <p>Documento: {passenger.passengerIdNumber}</p>
        <p>{result.message}</p>
        <div className="oficinista-operations__actions">
          <button
            type="button"
            className="oficinista-operations__button"
            disabled={busy}
            onClick={() => void onCategory(passenger, true)}
          >
            Confirmar
          </button>
          <button
            type="button"
            className="oficinista-operations__button--danger"
            disabled={busy}
            onClick={() => void onCategory(passenger, false)}
          >
            No corresponde
          </button>
        </div>
      </div>
    );
  }

  if (result.kind === 'rejected') {
    return (
      <div className="personal-bus__result personal-bus__result--error" role="status">
        <strong>Boleto rechazado</strong>
        <p>{summary}</p>
        <p>La persona no sube. Puede cambiar su boleto en la oficina por uno de su categoría.</p>
      </div>
    );
  }

  return (
    <div className="personal-bus__result personal-bus__result--ok" role="status">
      <strong>Boleto válido</strong>
      <p>{summary}</p>
      <p>{result.message}</p>
    </div>
  );
}
