import { Link } from 'react-router-dom';
import { useAuth } from '../../auth/context/useAuth';
import type { TripSearchResult } from '../services/trip.service';

function formatDeparture(value: string): string {
  const hasTimezone = /([zZ]|[+-]\d{2}:\d{2})$/.test(value);

  if (!hasTimezone) {
    const [date, time] = value.split('T');
    if (date && time) {
      const [year, month, day] = date.split('-');
      return `${day}/${month}/${year} · ${time.slice(0, 5)}`;
    }
    return value;
  }

  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;

  return new Intl.DateTimeFormat('es-EC', {
    timeZone: 'America/Guayaquil',
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(parsed);
}

function formatDuration(minutes: number | null): string {
  if (minutes === null) return 'No especificada';
  const hours = Math.floor(minutes / 60);
  const remaining = minutes % 60;
  if (hours === 0) return `${remaining} min`;
  return remaining > 0 ? `${hours} h ${remaining} min` : `${hours} h`;
}

function formatPrice(value: string | number): string {
  return new Intl.NumberFormat('es-EC', {
    style: 'currency',
    currency: 'USD',
  }).format(Number(value));
}

function isTripPast(trip: TripSearchResult): boolean {
  if (trip.isPast !== undefined) return trip.isPast;
  const parsed = new Date(trip.departureAt).getTime();
  return !Number.isNaN(parsed) && parsed <= Date.now();
}

/**
 * Botón «Reservar» del buscador público. Un pasajero con sesión va directo a la
 * selección de asientos; sin sesión, se pide iniciar sesión y, al hacerlo, el
 * inicio de sesión devuelve al usuario a ese mismo viaje.
 */
function ReserveTripLink({ seatSelectionPath }: { seatSelectionPath: string }) {
  const { account } = useAuth();
  const hasPassengerSession = account?.accountType === 'passenger';

  return (
    <Link
      to={hasPassengerSession ? seatSelectionPath : '/login'}
      state={hasPassengerSession ? undefined : { returnTo: seatSelectionPath }}
      className="passenger-trip-card__button passenger-trip-card__button--reserve"
    >
      Reservar
    </Link>
  );
}

/** Un viaje de los resultados de búsqueda, con sus datos y acciones. */
export function TripRow({ trip, isPublic }: { trip: TripSearchResult; isPublic: boolean }) {
  const past = isTripPast(trip);

  return (
    <article className={`passenger-trip-card${past ? ' passenger-trip-card--past' : ''}`}>
      <header className="passenger-trip-card__header">
        <div className="passenger-trip-card__company">
          <span className="passenger-trip-card__caption">COOPERATIVA</span>
          <h3>{trip.cooperativeName}</h3>
        </div>

        <div className="passenger-trip-card__status-wrap">
          {past ? (
            <span className="passenger-trip-badge passenger-trip-badge--past">
              ⛔ Salida pasada
            </span>
          ) : (
            <span className="passenger-trip-badge passenger-trip-badge--active">
              🟢 Salida disponible
            </span>
          )}
          <span className="passenger-trip-card__id">Viaje #{trip.tripId}</span>
        </div>
      </header>

      <div className="passenger-trip-card__route-line">
        <span className="passenger-trip-card__city">{trip.originCityName}</span>
        <span className="passenger-trip-card__arrow" aria-hidden="true">
          ➔
        </span>
        <span className="passenger-trip-card__city">{trip.destinationCityName}</span>
      </div>

      <div className="passenger-trip-card__meta">
        <div className="passenger-trip-card__meta-item">
          <span>Horario de Salida</span>
          <strong>{formatDeparture(trip.departureAt)}</strong>
        </div>

        <div className="passenger-trip-card__meta-item">
          <span>Duración estimada</span>
          <strong>{formatDuration(trip.durationMinutes)}</strong>
        </div>

        <div className="passenger-trip-card__meta-item">
          <span>Unidad de transporte</span>
          <strong>Bus #{trip.busNumber}</strong>
        </div>

        {trip.totalSeats !== undefined && (
          <div className="passenger-trip-card__meta-item">
            <span>Disponibilidad</span>
            <strong
              style={{
                color:
                  (trip.availableSeats ?? 0) <= 5
                    ? '#b91c1c'
                    : (trip.availableSeats ?? 0) <= 15
                      ? '#d97706'
                      : '#15803d',
              }}
            >
              {trip.availableSeats ?? 0} de {trip.totalSeats} asientos libres
            </strong>
          </div>
        )}
      </div>

      <div className="passenger-trip-card__fares">
        <span>Tarifas base:</span>
        <div className="passenger-trip-card__fare-tags">
          {trip.fares.length > 0 ? (
            trip.fares.map((fare) => (
              <span key={fare.seatType} className="passenger-trip-card__fare-tag">
                {fare.seatType.toUpperCase()}: <strong>{formatPrice(fare.price)}</strong>
              </span>
            ))
          ) : (
            <span className="passenger-trip-card__fare-tag">Tarifas no configuradas</span>
          )}
        </div>
      </div>

      {past ? (
        <div className="passenger-trip-card__action-box">
          <button
            type="button"
            disabled
            className="passenger-trip-card__button passenger-trip-card__button--disabled"
            title="Esta salida ya pasó y no permite compras ni reservas"
          >
            Salida cerrada
          </button>
          <p className="passenger-trip-card__past-hint">
            Este viaje ya partió o su horario de salida ya concluyó.
          </p>
        </div>
      ) : (
        <div className="passenger-trip-card__action-box">
          <Link
            to={
              isPublic
                ? `/viajes/${trip.tripId}/asientos?origen=${trip.originCityId}&destino=${trip.destinationCityId}`
                : `/pasajero/viajes/${trip.tripId}/asientos?origen=${trip.originCityId}&destino=${trip.destinationCityId}`
            }
            className="passenger-trip-card__button passenger-trip-card__button--primary"
          >
            {isPublic ? 'Ver asientos y tarifas' : 'Comprar / Reservar boleto'}
          </Link>
          {isPublic && (
            <ReserveTripLink
              seatSelectionPath={`/pasajero/viajes/${trip.tripId}/asientos?origen=${trip.originCityId}&destino=${trip.destinationCityId}`}
            />
          )}
        </div>
      )}
    </article>
  );
}
