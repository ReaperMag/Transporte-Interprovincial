import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  cancelPassengerReservation,
  getPassengerReservations,
  type ReservationRead,
} from '../services/reservation.service';
import { getPassengerPaymentMethods, type PaymentInfo } from '../services/payment.service';
import { ReservationPriceBreakdown } from '../components/ReservationPriceBreakdown';
import './PassengerTripSearchPage.css';

// Estados que el backend permite cancelar.
const cancellableStatuses = ['pending_payment'];

function canCancelReservation(status: string): boolean {
  return cancellableStatuses.includes(status);
}

function getStatusLabel(status: string): string {
  switch (status) {
    case 'pending_payment':
      return 'Pendiente de pago';
    case 'payment_review':
      return 'Pago en revisión';
    case 'confirmed':
      return 'Confirmada';
    case 'expired':
      return 'Vencida';
    case 'cancelled':
      return 'Cancelada';
    default:
      return status;
  }
}

function formatMoney(value: string | number): string {
  return new Intl.NumberFormat('es-EC', {
    style: 'currency',
    currency: 'USD',
  }).format(Number(value));
}

function formatDate(value: string): string {
  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return value;
  }

  return date.toLocaleString('es-EC', {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: 'America/Guayaquil',
  });
}

export function PassengerReservationsPage() {
  const [reservations, setReservations] = useState<ReservationRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [paymentInfo, setPaymentInfo] = useState<PaymentInfo | null>(null);
  const [paymentInfoError, setPaymentInfoError] = useState<string | null>(null);

  // Controlar la cancelación de reservas.
  const [cancellingId, setCancellingId] = useState<number | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  // Consultar las reservas del usuario autenticado.
  useEffect(() => {
    let active = true;

    async function loadReservations() {
      setLoading(true);
      setError(null);

      try {
        const result = await getPassengerReservations();

        if (active) {
          setReservations(result);
        }
      } catch (err) {
        if (active) {
          setError(
            err instanceof Error ? err.message : 'Ocurrió un error al consultar tus reservas.',
          );
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }

    void loadReservations();

    return () => {
      active = false;
    };
  }, [refreshKey]);

  useEffect(() => {
    let active = true;
    void getPassengerPaymentMethods()
      .then((result) => {
        if (active) setPaymentInfo(result);
      })
      .catch((err: unknown) => {
        if (active) {
          setPaymentInfoError(
            err instanceof Error ? err.message : 'No se pudieron cargar los datos de pago.',
          );
        }
      });
    return () => {
      active = false;
    };
  }, []);

  function handleRefresh() {
    if (loading || cancellingId !== null) return;

    setActionError(null);
    setSuccessMessage(null);
    setRefreshKey((current) => current + 1);
  }

  // Solicitar la cancelación de una reserva.
  async function handleCancelReservation(reservationId: number) {
    if (cancellingId !== null || loading) return;

    const reservation = reservations.find((item) => item.id === reservationId);

    if (!reservation || !canCancelReservation(reservation.status)) {
      return;
    }

    const confirmed = window.confirm(
      `¿Estás seguro de cancelar la reserva #${reservationId}?\n\n` +
        'Los asientos reservados serán liberados. Esta acción no se puede deshacer.',
    );

    if (!confirmed) return;

    setCancellingId(reservationId);
    setActionError(null);
    setSuccessMessage(null);

    try {
      const updatedReservation = await cancelPassengerReservation(reservationId);

      // Actualizar la reserva con la respuesta real del backend.
      setReservations((current) =>
        current.map((item) => (item.id === reservationId ? updatedReservation : item)),
      );

      setSuccessMessage(`La reserva #${reservationId} fue cancelada correctamente.`);
    } catch (err) {
      setActionError(
        err instanceof Error
          ? `Reserva #${reservationId}: ${err.message}`
          : `No se pudo cancelar la reserva #${reservationId}.`,
      );
    } finally {
      setCancellingId(null);
    }
  }

  return (
    <section className="passenger-trip-search">
      <header className="passenger-trip-search__header">
        <p className="passenger-trip-search__eyebrow">MIS VIAJES</p>

        <h1>Mis reservas</h1>

        <p>Consulta tus reservas, revisa sus estados y cancela aquellas que todavía lo permitan.</p>
      </header>

      {/* Acciones principales */}
      <div
        style={{
          display: 'flex',
          gap: '1rem',
          alignItems: 'center',
          flexWrap: 'wrap',
          marginBottom: '1.5rem',
        }}
      >
        <button
          type="button"
          className="passenger-trip-search__button"
          onClick={handleRefresh}
          disabled={loading || cancellingId !== null}
        >
          {loading ? 'Actualizando...' : 'Actualizar reservas'}
        </button>

        <Link
          className="passenger-trip-search__button passenger-trip-search__button--secondary"
          to="/pasajero"
        >
          Buscar otro viaje
        </Link>
      </div>

      {/* Mensajes de operaciones */}
      {successMessage && (
        <p role="status" style={{ color: '#15803d' }}>
          {successMessage}
        </p>
      )}

      {actionError && (
        <p role="alert" className="passenger-trip-search__error">
          {actionError}
        </p>
      )}

      {/* Cargando reservas */}
      {loading && <p role="status">Cargando tus reservas...</p>}

      {/* Error de consulta */}
      {error && (
        <div role="alert" className="passenger-trip-search__error">
          <p>{error}</p>
          <p>Puedes intentar actualizar nuevamente.</p>
        </div>
      )}

      {/* Sin reservas */}
      {!loading && !error && reservations.length === 0 && (
        <div className="passenger-trip-search__results">
          <h2>Aún no tienes reservas</h2>

          <p>
            Cuando realices una reserva, podrás consultar aquí los datos de tu viaje y los asientos
            apartados.
          </p>

          <Link
            className="passenger-trip-search__button passenger-trip-search__button--secondary"
            to="/pasajero"
          >
            Buscar viajes disponibles
          </Link>
        </div>
      )}

      {/* Listado de reservas */}
      {!loading && !error && reservations.length > 0 && (
        <div className="passenger-trip-search__results">
          <h2>Reservas registradas</h2>

          <p>
            Tienes {reservations.length}{' '}
            {reservations.length === 1 ? 'reserva registrada' : 'reservas registradas'}.
          </p>

          <div className="passenger-stub-list">
            {reservations.map((reservation) => {
              // Las reservas vendidas en oficina las gestiona la cooperativa:
              // el pasajero puede verlas, pero no pagarlas ni cancelarlas aquí.
              const isOfficeSale = reservation.channel === 'office';
              const canCancel = !isOfficeSale && canCancelReservation(reservation.status);
              const isCancelling = cancellingId === reservation.id;
              const isClosed =
                reservation.status === 'cancelled' || reservation.status === 'expired';

              return (
                <article
                  key={reservation.id}
                  className={`passenger-stub${isClosed ? ' passenger-stub--inactive' : ''}`}
                >
                  <div className="passenger-stub__body">
                    <div className="passenger-stub__top">
                      <span className="passenger-stub__kicker">Reserva #{reservation.id}</span>
                      {isOfficeSale && (
                        <span className="passenger-history__channel">Comprado en oficina</span>
                      )}
                    </div>

                    <h3 className="passenger-stub__route">
                      {reservation.originCityName}
                      <span aria-hidden="true">→</span>
                      {reservation.destinationCityName}
                    </h3>

                    <p className="passenger-stub__date">
                      Salida: {formatDate(reservation.departureAt)}
                    </p>

                    {reservation.expiresAt && reservation.status === 'pending_payment' && (
                      <p className="passenger-stub__note">
                        Paga antes de: {formatDate(reservation.expiresAt)}
                      </p>
                    )}

                    {reservation.seats.length > 0 ? (
                      <ReservationPriceBreakdown
                        seats={reservation.seats}
                        total={reservation.total}
                      />
                    ) : (
                      <p className="passenger-stub__note">
                        No hay asientos registrados en esta reserva. Total:{' '}
                        {formatMoney(reservation.total)}
                      </p>
                    )}

                    {isOfficeSale && reservation.status !== 'confirmed' && (
                      <p className="passenger-stub__note">
                        Esta compra la gestiona la oficina de la cooperativa. Para pagarla o
                        cambiarla, acércate a una oficina.
                      </p>
                    )}

                    {!isOfficeSale && reservation.status === 'pending_payment' && (
                      <section
                        className="passenger-stub__payment"
                        aria-label={`Datos de pago de la reserva ${reservation.id}`}
                      >
                        <h4>Completa el pago para confirmar tu boleto</h4>
                        {paymentInfoError && (
                          <p role="alert" className="passenger-trip-search__error">
                            {paymentInfoError}
                          </p>
                        )}
                        {paymentInfo && (
                          <>
                            {paymentInfo.isDemo && (
                              <p role="note">
                                <strong>Datos de ejemplo:</strong> no realices pagos reales a esta
                                cuenta.
                              </p>
                            )}
                            <dl className="passenger-stub__facts">
                              <div>
                                <dt>Banco</dt>
                                <dd>
                                  {paymentInfo.bankName} · {paymentInfo.accountType}
                                </dd>
                              </div>
                              <div>
                                <dt>Cuenta</dt>
                                <dd>{paymentInfo.accountNumber}</dd>
                              </div>
                              <div>
                                <dt>Titular</dt>
                                <dd>{paymentInfo.accountHolder}</dd>
                              </div>
                              <div>
                                <dt>Cédula/RUC</dt>
                                <dd>{paymentInfo.accountIdNumber}</dd>
                              </div>
                              <div>
                                <dt>Correo</dt>
                                <dd>{paymentInfo.accountEmail}</dd>
                              </div>
                            </dl>
                          </>
                        )}
                      </section>
                    )}

                    {canCancel && (
                      <p className="passenger-stub__note">
                        Puedes cancelar mientras la reserva esté pendiente y no hayas enviado la
                        evidencia de pago.
                      </p>
                    )}
                  </div>

                  <div className="passenger-stub__stub">
                    <span
                      className={`passenger-stub__status passenger-stub__status--${reservation.status}`}
                    >
                      {getStatusLabel(reservation.status)}
                    </span>

                    <div className="passenger-stub__amount">
                      <small>Total</small>
                      <strong>{formatMoney(reservation.total)}</strong>
                    </div>

                    <div className="passenger-stub__actions">
                      {reservation.status === 'confirmed' && (
                        <Link
                          to={`/pasajero/boletos?reserva=${reservation.id}`}
                          className="passenger-trip-search__button"
                        >
                          Ver boletos
                        </Link>
                      )}

                      {!isOfficeSale && reservation.status === 'pending_payment' && (
                        <Link
                          to={`/pasajero/reservas/${reservation.id}/pago`}
                          className="passenger-trip-search__button"
                        >
                          Subir comprobante
                        </Link>
                      )}

                      {!isOfficeSale &&
                        (reservation.status === 'payment_review' ||
                          reservation.status === 'confirmed') && (
                          <Link
                            to={`/pasajero/reservas/${reservation.id}/pago`}
                            className="passenger-trip-search__button passenger-trip-search__button--secondary"
                          >
                            Estado del pago
                          </Link>
                        )}

                      {canCancel && (
                        <button
                          type="button"
                          className="passenger-stub__cancel"
                          onClick={() => {
                            void handleCancelReservation(reservation.id);
                          }}
                          disabled={cancellingId !== null || loading}
                        >
                          {isCancelling ? 'Cancelando...' : 'Cancelar reserva'}
                        </button>
                      )}
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        </div>
      )}
    </section>
  );
}
