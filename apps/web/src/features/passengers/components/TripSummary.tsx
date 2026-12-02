import type { TripSearchResult } from '../services/trip.service';
import {
  formatDuration,
  formatPrice,
  getApproximateArrival,
  getDepartureParts,
} from './tripFormat';

/** Nombre legible del tipo de asiento. */
function formatSeatType(seatType: string): string {
  if (seatType === 'vip') return 'VIP';
  return seatType.charAt(0).toUpperCase() + seatType.slice(1);
}

/**
 * Resumen del viaje elegido en la lista: detalles del viaje y precio de los boletos.
 * Sin viaje elegido muestra cómo empezar.
 */
export function TripSummary({ trip }: { trip: TripSearchResult | null }) {
  if (!trip) {
    return (
      <div className="passenger-trip-summary passenger-trip-summary--empty">
        <p>Selecciona un viaje para ver el precio y el total.</p>
      </div>
    );
  }

  const departure = getDepartureParts(trip.departureAt);
  const arrival = getApproximateArrival(departure.time, trip.durationMinutes);

  return (
    <div className="passenger-trip-summary">
      <p className="passenger-trip-summary__eyebrow">Resumen del viaje</p>
      <h3 className="passenger-trip-summary__route">
        {trip.originCityName} <span aria-hidden="true">➔</span> {trip.destinationCityName}
      </h3>

      <dl className="passenger-trip-summary__details">
        <div>
          <dt>Salida</dt>
          <dd>
            {departure.date} · {departure.time}
          </dd>
        </div>
        {arrival && (
          <div>
            <dt>Llegada aprox.</dt>
            <dd>
              ≈ {arrival.time}
              {arrival.extraDays > 0 &&
                ` (+${arrival.extraDays} ${arrival.extraDays === 1 ? 'día' : 'días'})`}
            </dd>
          </div>
        )}
        <div>
          <dt>Duración</dt>
          <dd>{formatDuration(trip.durationMinutes)}</dd>
        </div>
        <div>
          <dt>Cooperativa</dt>
          <dd>{trip.cooperativeName}</dd>
        </div>
        <div>
          <dt>Bus</dt>
          <dd>#{trip.busNumber}</dd>
        </div>
        {trip.totalSeats !== undefined && (
          <div>
            <dt>Asientos libres</dt>
            <dd>
              {trip.availableSeats ?? 0} de {trip.totalSeats}
            </dd>
          </div>
        )}
      </dl>

      <h4 className="passenger-trip-summary__subtitle">Precio por boleto</h4>
      {trip.fares.length > 0 ? (
        <ul className="passenger-trip-summary__fares">
          {trip.fares.map((fare) => (
            <li key={fare.seatType}>
              <span>{formatSeatType(fare.seatType)}</span>
              <strong>{formatPrice(fare.price)}</strong>
            </li>
          ))}
        </ul>
      ) : (
        <p className="passenger-trip-summary__note">Tarifas no configuradas.</p>
      )}
    </div>
  );
}
