import { Link } from 'react-router-dom';
import { useAuth } from '../../auth/context/useAuth';
import type { TripSearchResult } from '../services/trip.service';

interface DepartureParts {
  date: string;
  time: string;
}

/** Separa la salida en fecha (dd/mm/aaaa) y hora (hh:mm), en la hora de Ecuador. */
function getDepartureParts(value: string): DepartureParts {
  const hasTimezone = /([zZ]|[+-]\d{2}:\d{2})$/.test(value);

  if (!hasTimezone) {
    const [date, time] = value.split('T');
    if (date && time) {
      const [year, month, day] = date.split('-');
      return { date: `${day}/${month}/${year}`, time: time.slice(0, 5) };
    }
    return { date: value, time: '' };
  }

  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return { date: value, time: '' };

  const options = { timeZone: 'America/Guayaquil' } as const;
  return {
    date: new Intl.DateTimeFormat('es-EC', {
      ...options,
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
    }).format(parsed),
    time: new Intl.DateTimeFormat('es-EC', {
      ...options,
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
    }).format(parsed),
  };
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
 * Hora de llegada aproximada (hh:mm) a partir de la hora de salida y la duración de la
 * ruta. Indica cuántos días después llega si el viaje pasa la medianoche.
 */
function getApproximateArrival(
  departureTime: string,
  durationMinutes: number | null,
): { time: string; extraDays: number } | null {
  const match = /^(\d{2}):(\d{2})$/.exec(departureTime);
  if (!match || durationMinutes === null) return null;

  const totalMinutes = Number(match[1]) * 60 + Number(match[2]) + durationMinutes;
  const minutesOfDay = totalMinutes % (24 * 60);
  const hours = String(Math.floor(minutesOfDay / 60)).padStart(2, '0');
  const minutes = String(minutesOfDay % 60).padStart(2, '0');
  return { time: `${hours}:${minutes}`, extraDays: Math.floor(totalMinutes / (24 * 60)) };
}

/** Tarifa más baja del viaje, para comparar los viajes de un vistazo. */
function getLowestFare(fares: TripSearchResult['fares']): number | null {
  const prices = fares.map((fare) => Number(fare.price)).filter((price) => !Number.isNaN(price));
  return prices.length > 0 ? Math.min(...prices) : null;
}

/** Nivel de disponibilidad para colorear los asientos libres. */
function getSeatLevel(availableSeats: number): 'low' | 'medium' | 'high' {
  if (availableSeats <= 5) return 'low';
  if (availableSeats <= 15) return 'medium';
  return 'high';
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
      className="passenger-trip-row__button passenger-trip-row__button--reserve"
    >
      Reservar
    </Link>
  );
}

/**
 * Un viaje de los resultados de búsqueda, en una fila horizontal de ancho completo.
 *
 * La fila es una cuadrícula con el área «main» (las columnas de datos y acciones).
 * Queda preparada para sumar debajo un área «details» (el «ver más» con los datos
 * del bus) sin cambiar el resto de la fila.
 */
export function TripRow({ trip, isPublic }: { trip: TripSearchResult; isPublic: boolean }) {
  const past = isTripPast(trip);
  const departure = getDepartureParts(trip.departureAt);
  const arrival = getApproximateArrival(departure.time, trip.durationMinutes);
  const lowestFare = getLowestFare(trip.fares);
  const seatsQuery = `origen=${trip.originCityId}&destino=${trip.destinationCityId}`;
  const seatSelectionPath = `/pasajero/viajes/${trip.tripId}/asientos?${seatsQuery}`;

  return (
    <article
      className={`passenger-trip-row${past ? ' passenger-trip-row--past' : ''}`}
      aria-label={`Viaje de ${trip.originCityName} a ${trip.destinationCityName}, salida ${departure.time}`}
    >
      <div className="passenger-trip-row__main">
        <div className="passenger-trip-row__cell passenger-trip-row__schedule">
          <span className="passenger-trip-row__label">Salida</span>
          <strong className="passenger-trip-row__time">{departure.time}</strong>
          <span className="passenger-trip-row__muted">{departure.date}</span>
          {arrival && (
            <span
              className="passenger-trip-row__arrival"
              title="Hora aproximada, calculada con la duración de la ruta"
            >
              Llegada ≈ {arrival.time}
              {arrival.extraDays > 0 &&
                ` (+${arrival.extraDays} ${arrival.extraDays === 1 ? 'día' : 'días'})`}
            </span>
          )}
          <span className="passenger-trip-row__muted">
            Duración: {formatDuration(trip.durationMinutes)}
          </span>
        </div>

        <div className="passenger-trip-row__cell passenger-trip-row__route">
          <span className="passenger-trip-row__label">Ruta</span>
          <strong className="passenger-trip-row__route-line">
            <span>{trip.originCityName}</span>
            <span className="passenger-trip-row__arrow" aria-hidden="true">
              ➔
            </span>
            <span>{trip.destinationCityName}</span>
          </strong>
          <span className="passenger-trip-row__status">
            {past ? (
              <span className="passenger-trip-badge passenger-trip-badge--past">
                ⛔ Salida pasada
              </span>
            ) : (
              <span className="passenger-trip-badge passenger-trip-badge--active">
                🟢 Salida disponible
              </span>
            )}
            <span className="passenger-trip-row__muted">Viaje #{trip.tripId}</span>
          </span>
        </div>

        <div className="passenger-trip-row__cell passenger-trip-row__company">
          <span className="passenger-trip-row__label">Cooperativa</span>
          <strong>{trip.cooperativeName}</strong>
          <span className="passenger-trip-row__muted">Bus #{trip.busNumber}</span>
        </div>

        <div className="passenger-trip-row__cell passenger-trip-row__seats">
          <span className="passenger-trip-row__label">Asientos</span>
          {trip.totalSeats !== undefined ? (
            <strong
              className={`passenger-trip-row__seat-count passenger-trip-row__seat-count--${getSeatLevel(
                trip.availableSeats ?? 0,
              )}`}
            >
              {trip.availableSeats ?? 0} de {trip.totalSeats} libres
            </strong>
          ) : (
            <span className="passenger-trip-row__muted">Sin información</span>
          )}
        </div>

        <div className="passenger-trip-row__cell passenger-trip-row__fares">
          <span className="passenger-trip-row__label">Precio</span>
          {lowestFare !== null && (
            <strong className="passenger-trip-row__price">
              <small>Desde</small> {formatPrice(lowestFare)}
            </strong>
          )}
          <div className="passenger-trip-row__fare-tags">
            {trip.fares.length > 0 ? (
              trip.fares.map((fare) => (
                <span key={fare.seatType} className="passenger-trip-row__fare-tag">
                  {fare.seatType.toUpperCase()}: <strong>{formatPrice(fare.price)}</strong>
                </span>
              ))
            ) : (
              <span className="passenger-trip-row__fare-tag">Tarifas no configuradas</span>
            )}
          </div>
        </div>

        <div className="passenger-trip-row__cell passenger-trip-row__actions">
          {past ? (
            <>
              <button
                type="button"
                disabled
                className="passenger-trip-row__button passenger-trip-row__button--disabled"
                title="Esta salida ya pasó y no permite compras ni reservas"
              >
                Salida cerrada
              </button>
              <p className="passenger-trip-row__past-hint">
                Este viaje ya partió o su horario de salida ya concluyó.
              </p>
            </>
          ) : (
            <>
              <Link
                to={isPublic ? `/viajes/${trip.tripId}/asientos?${seatsQuery}` : seatSelectionPath}
                className="passenger-trip-row__button passenger-trip-row__button--primary"
              >
                {isPublic ? 'Ver asientos y tarifas' : 'Comprar / Reservar boleto'}
              </Link>
              {isPublic && <ReserveTripLink seatSelectionPath={seatSelectionPath} />}
            </>
          )}
        </div>
      </div>
    </article>
  );
}
