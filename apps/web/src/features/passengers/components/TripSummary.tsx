import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import type { TripSearchResult } from '../services/trip.service';
import { ReserveTripLink } from './ReserveTripLink';
import {
  formatDuration,
  formatPrice,
  getApproximateArrival,
  getDepartureParts,
  getSeatSelectionPath,
} from './tripFormat';

/** Nombre legible del tipo de asiento. */
function formatSeatType(seatType: string): string {
  if (seatType === 'vip') return 'VIP';
  return seatType.charAt(0).toUpperCase() + seatType.slice(1);
}

/** Máximo de boletos por reserva (igual que el límite de asientos por reserva de la API). */
const MAX_TICKETS_PER_RESERVATION = 10;

/**
 * Resumen del viaje elegido en la lista: detalles, precio de los boletos y total.
 * Sin viaje elegido muestra cómo empezar.
 */
interface TripSummaryProps {
  trip: TripSearchResult | null;
  /** El resumen va debajo de la lista (pantallas angostas): se ofrece una barra inferior. */
  isStacked?: boolean;
}

export function TripSummary({ trip, isStacked = false }: TripSummaryProps) {
  if (!trip) {
    return (
      <div className="passenger-trip-summary passenger-trip-summary--empty">
        <p>Selecciona un viaje para ver el precio y el total.</p>
      </div>
    );
  }

  // La clave reinicia el tipo de asiento y la cantidad al elegir otro viaje.
  return <SelectedTripSummary key={trip.tripId} trip={trip} isStacked={isStacked} />;
}

function SelectedTripSummary({ trip, isStacked }: { trip: TripSearchResult; isStacked: boolean }) {
  const summaryRef = useRef<HTMLDivElement>(null);
  const [isSummaryVisible, setIsSummaryVisible] = useState(false);
  const faresByPrice = [...trip.fares].sort((a, b) => Number(a.price) - Number(b.price));
  const [seatType, setSeatType] = useState(faresByPrice[0]?.seatType ?? '');
  const [tickets, setTickets] = useState(1);

  const maxTickets = Math.max(
    0,
    Math.min(MAX_TICKETS_PER_RESERVATION, trip.availableSeats ?? MAX_TICKETS_PER_RESERVATION),
  );
  const selectedFare = trip.fares.find((fare) => fare.seatType === seatType);
  const total = selectedFare && maxTickets > 0 ? Number(selectedFare.price) * tickets : null;

  // La barra inferior solo hace falta mientras el resumen no se ve en pantalla.
  useEffect(() => {
    const summary = summaryRef.current;
    if (!summary) return;
    const observer = new IntersectionObserver(([entry]) =>
      setIsSummaryVisible(entry.isIntersecting),
    );
    observer.observe(summary);
    return () => observer.disconnect();
  }, []);

  const showBar = isStacked && !isSummaryVisible;

  // Mientras la barra está visible, deja espacio al final de la página para no tapar nada.
  useEffect(() => {
    if (!showBar) return;
    document.body.classList.add('has-trip-summary-bar');
    return () => document.body.classList.remove('has-trip-summary-bar');
  }, [showBar]);

  const departure = getDepartureParts(trip.departureAt);
  const arrival = getApproximateArrival(departure.time, trip.durationMinutes);

  return (
    <div className="passenger-trip-summary" ref={summaryRef} tabIndex={-1}>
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

      {faresByPrice.length > 0 ? (
        <fieldset className="passenger-trip-summary__fieldset">
          <legend className="passenger-trip-summary__subtitle">Tipo de asiento</legend>
          {faresByPrice.map((fare) => (
            <label key={fare.seatType} className="passenger-trip-summary__fare-option">
              <input
                type="radio"
                name={`seat-type-${trip.tripId}`}
                value={fare.seatType}
                checked={fare.seatType === seatType}
                onChange={() => setSeatType(fare.seatType)}
              />
              <span>{formatSeatType(fare.seatType)}</span>
              <strong>{formatPrice(fare.price)}</strong>
            </label>
          ))}
        </fieldset>
      ) : (
        <p className="passenger-trip-summary__note">Tarifas no configuradas.</p>
      )}

      {maxTickets > 0 ? (
        <div className="passenger-trip-summary__tickets">
          <span className="passenger-trip-summary__subtitle" id={`tickets-${trip.tripId}`}>
            Boletos
          </span>
          <div
            className="passenger-trip-summary__stepper"
            role="group"
            aria-labelledby={`tickets-${trip.tripId}`}
          >
            <button
              type="button"
              aria-label="Quitar un boleto"
              disabled={tickets <= 1}
              onClick={() => setTickets((value) => Math.max(1, value - 1))}
            >
              −
            </button>
            <output aria-live="polite">{tickets}</output>
            <button
              type="button"
              aria-label="Agregar un boleto"
              disabled={tickets >= maxTickets}
              onClick={() => setTickets((value) => Math.min(maxTickets, value + 1))}
            >
              +
            </button>
          </div>
        </div>
      ) : (
        <p className="passenger-trip-summary__note">No quedan asientos libres en este viaje.</p>
      )}

      {total !== null && selectedFare && (
        <div className="passenger-trip-summary__total">
          <p className="passenger-trip-summary__breakdown">
            <span>
              {tickets} × {formatSeatType(selectedFare.seatType)}
            </span>
            <span>{formatPrice(selectedFare.price)} c/u</span>
          </p>
          <p className="passenger-trip-summary__total-line">
            <span>Total estimado</span>
            <strong>{formatPrice(total)}</strong>
          </p>
          <p className="passenger-trip-summary__note">
            Total estimado para pasajeros regulares. Los descuentos de ley (menores de edad, tercera
            edad y personas con discapacidad) se aplican al registrar a los pasajeros. El total
            final se confirma al crear la reserva.
          </p>
          <p className="passenger-trip-summary__note">
            La disponibilidad de cada tipo de asiento se confirma al elegir los asientos.
          </p>
        </div>
      )}

      {total !== null ? (
        <ReserveTripLink
          seatSelectionPath={getSeatSelectionPath(trip)}
          className="passenger-trip-row__button passenger-trip-row__button--reserve passenger-trip-summary__continue"
        >
          Continuar con la reserva
        </ReserveTripLink>
      ) : (
        <button
          type="button"
          disabled
          className="passenger-trip-row__button passenger-trip-row__button--disabled passenger-trip-summary__continue"
        >
          Continuar con la reserva
        </button>
      )}

      {showBar &&
        createPortal(
          <div className="passenger-trip-summary-bar" role="region" aria-label="Viaje elegido">
            <div className="passenger-trip-summary-bar__info">
              <span>
                {trip.originCityName} ➔ {trip.destinationCityName} · {departure.time}
              </span>
              {total !== null && <strong>Total estimado {formatPrice(total)}</strong>}
            </div>
            <button
              type="button"
              className="passenger-trip-summary-bar__button"
              onClick={() => {
                summaryRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
                summaryRef.current?.focus({ preventScroll: true });
              }}
            >
              Ver resumen
            </button>
          </div>,
          document.body,
        )}
    </div>
  );
}
