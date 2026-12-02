import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  getPassengerTickets,
  getPassengerReservationTickets,
  getPassengerTicketQrUrl,
  getPassengerGoogleWalletUrl,
  getPassengerTicketImage,
  type TicketRead,
  type TicketValidity,
} from '../services/ticket.service';
import './PassengerTripSearchPage.css';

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

function getValidityLabel(validity: TicketValidity): string {
  switch (validity) {
    case 'valid':
      return 'Válido para abordar';
    case 'used':
      return 'Utilizado';
    case 'cancelled':
      return 'Cancelado';
    case 'expired':
      return 'Vencido';
    case 'rejected':
      return 'Rechazado al abordar: cámbialo en la oficina';
    default:
      return validity;
  }
}

function getCategoryLabel(category: string): string {
  switch (category) {
    case 'regular':
      return 'Regular';
    case 'minor':
      return 'Menor de edad';
    case 'senior':
      return 'Tercera edad';
    case 'disability':
      return 'Discapacidad';
    default:
      return category;
  }
}

export function PassengerTicketsPage() {
  const [searchParams] = useSearchParams();

  const reservationParam = searchParams.get('reserva');

  const parsedReservationId = reservationParam === null ? null : Number(reservationParam);

  const reservationId =
    parsedReservationId !== null &&
    Number.isSafeInteger(parsedReservationId) &&
    parsedReservationId > 0
      ? parsedReservationId
      : null;

  const invalidReservationId = reservationParam !== null && reservationId === null;

  const [tickets, setTickets] = useState<TicketRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);

  // Mostrar únicamente el código QR solicitado por el pasajero.
  const [visibleQrId, setVisibleQrId] = useState<number | null>(null);
  const [qrErrorId, setQrErrorId] = useState<number | null>(null);

  // Controlar la generación del pase de Google Wallet y la descarga del boleto.
  const [walletAction, setWalletAction] = useState<{
    ticketId: number;
    provider: 'google' | 'download';
  } | null>(null);

  // Mostrar errores de Wallet únicamente en el boleto correspondiente.
  const [walletError, setWalletError] = useState<{
    ticketId: number;
    message: string;
  } | null>(null);

  useEffect(() => {
    let active = true;

    async function loadTickets() {
      setLoading(true);
      setError(null);
      setTickets([]);
      setVisibleQrId(null);
      setQrErrorId(null);
      setWalletError(null);

      if (invalidReservationId) {
        setError('El identificador de la reserva no es válido.');
        setLoading(false);
        return;
      }

      try {
        const result =
          reservationId === null
            ? await getPassengerTickets()
            : await getPassengerReservationTickets(reservationId);

        if (active) {
          setTickets(result);
        }
      } catch (err) {
        if (active) {
          setError(
            err instanceof Error ? err.message : 'Ocurrió un error al consultar tus boletos.',
          );
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }

    void loadTickets();

    return () => {
      active = false;
    };
  }, [reservationId, invalidReservationId, refreshKey]);

  // Actualizar la lista de boletos.
  function handleRefresh() {
    if (loading || walletAction !== null) return;

    setRefreshKey((current) => current + 1);
  }

  // Mostrar u ocultar el código QR.
  function handleToggleQr(ticketId: number) {
    setQrErrorId(null);

    setVisibleQrId((current) => (current === ticketId ? null : ticketId));
  }

  // Obtener y abrir el enlace de Google Wallet.
  async function handleGoogleWallet(ticketId: number) {
    if (walletAction !== null) return;

    setWalletError(null);
    setWalletAction({ ticketId, provider: 'google' });

    try {
      const url = await getPassengerGoogleWalletUrl(ticketId);

      // Abrir Google Wallet en la misma pestaña.
      window.location.assign(url);
    } catch (err) {
      setWalletError({
        ticketId,
        message:
          err instanceof Error
            ? err.message
            : 'No se pudo abrir Google Wallet. Inténtalo nuevamente.',
      });
    } finally {
      setWalletAction(null);
    }
  }

  // Descargar el boleto como imagen para guardarlo en la galería del celular.
  async function handleDownloadTicket(ticketId: number) {
    if (walletAction !== null) return;

    setWalletError(null);
    setWalletAction({ ticketId, provider: 'download' });

    try {
      const image = await getPassengerTicketImage(ticketId);
      const objectUrl = URL.createObjectURL(image);

      try {
        const link = document.createElement('a');

        link.href = objectUrl;
        link.download = `boleto-${ticketId}.png`;

        document.body.appendChild(link);
        link.click();
        link.remove();
      } finally {
        // Dar tiempo al navegador para iniciar la descarga.
        window.setTimeout(() => URL.revokeObjectURL(objectUrl), 60_000);
      }
    } catch (err) {
      setWalletError({
        ticketId,
        message: err instanceof Error ? err.message : 'No se pudo descargar el boleto.',
      });
    } finally {
      setWalletAction(null);
    }
  }

  return (
    <section className="passenger-trip-search">
      <header className="passenger-trip-search__header">
        <p className="passenger-trip-search__eyebrow">MIS VIAJES</p>

        <h1>
          {reservationId === null ? 'Mis boletos' : `Boletos de la reserva #${reservationId}`}
        </h1>

        <p>
          Consulta tus boletos emitidos, revisa la información del viaje y muestra el código QR para
          abordar.
        </p>
      </header>

      {/* Acciones principales */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: '1rem',
          flexWrap: 'wrap',
          marginBottom: '1.5rem',
        }}
      >
        <button
          type="button"
          className="passenger-trip-search__button"
          onClick={handleRefresh}
          disabled={loading || walletAction !== null}
        >
          {loading ? 'Actualizando...' : 'Actualizar boletos'}
        </button>

        {reservationParam !== null && (
          <Link
            className="passenger-trip-search__button passenger-trip-search__button--secondary"
            to="/pasajero/boletos"
          >
            Ver todos mis boletos
          </Link>
        )}

        <Link
          className="passenger-trip-search__button passenger-trip-search__button--secondary"
          to="/pasajero/reservas"
        >
          Mis reservas
        </Link>
      </div>

      {/* Estado de carga */}
      {loading && <p role="status">Cargando tus boletos...</p>}

      {/* Error de consulta */}
      {!loading && error && (
        <div role="alert" className="passenger-trip-search__error">
          <p>{error}</p>
          <p>Puedes intentar actualizar nuevamente.</p>
        </div>
      )}

      {/* Sin boletos */}
      {!loading && !error && tickets.length === 0 && (
        <div className="passenger-trip-search__results">
          <h2>Aún no tienes boletos emitidos</h2>

          <p>
            {reservationId === null
              ? 'Cuando se apruebe el pago de una reserva, sus boletos aparecerán aquí.'
              : 'Esta reserva todavía no tiene boletos emitidos.'}
          </p>

          <p>Los boletos se generan después de que el oficinista aprueba el pago.</p>

          <Link
            className="passenger-trip-search__button passenger-trip-search__button--secondary"
            to="/pasajero/reservas"
          >
            Consultar mis reservas
          </Link>
        </div>
      )}

      {/* Listado de boletos */}
      {!loading && !error && tickets.length > 0 && (
        <div className="passenger-trip-search__results">
          <h2>Boletos registrados</h2>

          <p>
            Tienes {tickets.length}{' '}
            {tickets.length === 1 ? 'boleto registrado' : 'boletos registrados'}.
          </p>

          <div className="passenger-stub-list">
            {tickets.map((ticket) => {
              const isValid = ticket.validity === 'valid';
              const isQrVisible = visibleQrId === ticket.id;
              const hasQrError = qrErrorId === ticket.id;

              // Identificar qué proveedor está procesando este boleto.
              const isGoogleLoading =
                walletAction?.ticketId === ticket.id && walletAction.provider === 'google';

              const isDownloadLoading =
                walletAction?.ticketId === ticket.id && walletAction.provider === 'download';

              const currentWalletError =
                walletError?.ticketId === ticket.id ? walletError.message : null;

              return (
                <article
                  key={ticket.id}
                  className={`passenger-stub${isValid ? '' : ' passenger-stub--inactive'}`}
                >
                  <div className="passenger-stub__body">
                    <div className="passenger-stub__top">
                      <span className="passenger-stub__kicker">{ticket.cooperativeName}</span>
                      {ticket.channel === 'office' && (
                        <span className="passenger-history__channel">Comprado en oficina</span>
                      )}
                    </div>

                    <h3 className="passenger-stub__route">
                      {ticket.originCityName}
                      <span aria-hidden="true">→</span>
                      {ticket.destinationCityName}
                    </h3>

                    <p className="passenger-stub__date">Salida: {formatDate(ticket.departureAt)}</p>

                    <dl className="passenger-stub__facts">
                      <div>
                        <dt>Pasajero</dt>
                        <dd>{ticket.passengerName}</dd>
                      </div>
                      <div>
                        <dt>Identificación</dt>
                        <dd>{ticket.passengerIdNumber}</dd>
                      </div>
                      <div>
                        <dt>Bus</dt>
                        <dd>{ticket.busNumber}</dd>
                      </div>
                      <div>
                        <dt>Categoría</dt>
                        <dd>{getCategoryLabel(ticket.passengerCategory)}</dd>
                      </div>
                      <div>
                        <dt>Precio</dt>
                        <dd>{formatMoney(ticket.price)}</dd>
                      </div>
                      <div>
                        <dt>Emitido</dt>
                        <dd>{formatDate(ticket.issuedAt)}</dd>
                      </div>
                    </dl>

                    <p className="passenger-stub__code">
                      Boleto #{ticket.id}
                      {ticket.reservationId !== null && ` · Reserva #${ticket.reservationId}`} ·
                      Código {ticket.code}
                    </p>

                    {isValid ? (
                      <div className="passenger-stub__actions passenger-stub__actions--row">
                        <button
                          type="button"
                          className="passenger-trip-search__button passenger-trip-search__button--secondary"
                          disabled={walletAction !== null}
                          onClick={() => void handleDownloadTicket(ticket.id)}
                          aria-busy={isDownloadLoading}
                        >
                          {isDownloadLoading ? 'Descargando boleto...' : 'Descargar boleto'}
                        </button>

                        <button
                          type="button"
                          className="passenger-trip-search__button passenger-trip-search__button--secondary"
                          disabled={walletAction !== null}
                          onClick={() => void handleGoogleWallet(ticket.id)}
                          aria-busy={isGoogleLoading}
                        >
                          {isGoogleLoading
                            ? 'Preparando Google Wallet...'
                            : 'Agregar a Google Wallet'}
                        </button>
                      </div>
                    ) : (
                      <p className="passenger-stub__note">
                        Este boleto no está vigente para abordar, por lo que no se muestra su código
                        QR.
                      </p>
                    )}

                    {/* Error de generación del pase */}
                    {currentWalletError && (
                      <div role="alert" className="passenger-trip-search__error">
                        <p>{currentWalletError}</p>
                      </div>
                    )}
                  </div>

                  <div className="passenger-stub__stub">
                    <span
                      className={`passenger-stub__status passenger-stub__status--${isValid ? 'confirmed' : 'cancelled'}`}
                    >
                      {getValidityLabel(ticket.validity)}
                    </span>

                    <div className="passenger-stub__amount">
                      <small>Asiento</small>
                      <strong>{ticket.seatNumber}</strong>
                    </div>

                    {isValid && (
                      <>
                        {isQrVisible &&
                          (hasQrError ? (
                            <p role="alert" className="passenger-stub__note">
                              No se pudo cargar el código QR. Inténtalo nuevamente.
                            </p>
                          ) : (
                            <img
                              className="passenger-stub__qr"
                              src={getPassengerTicketQrUrl(ticket.id)}
                              alt={`Código QR del boleto ${ticket.code}`}
                              width={160}
                              height={160}
                              onError={() => setQrErrorId(ticket.id)}
                            />
                          ))}

                        <button
                          type="button"
                          className="passenger-trip-search__button"
                          aria-expanded={isQrVisible}
                          onClick={() => handleToggleQr(ticket.id)}
                        >
                          {isQrVisible ? 'Ocultar QR' : 'Ver código QR'}
                        </button>

                        {isQrVisible && !hasQrError && (
                          <p className="passenger-stub__note">Presenta este código al abordar.</p>
                        )}
                      </>
                    )}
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
