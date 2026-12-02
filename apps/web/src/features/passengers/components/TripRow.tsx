import { useState } from 'react';
import { Link } from 'react-router-dom';
import type { TripSearchResult } from '../services/trip.service';
import { ReserveTripLink } from './ReserveTripLink';
import { TripRouteDetails } from './TripRouteDetails';
import {
  formatDuration,
  formatPrice,
  getApproximateArrival,
  getDepartureParts,
  getLowestFare,
  getSeatLevel,
  getSeatSelectionPath,
  isTripPast,
} from './tripFormat';

/**
 * Un viaje de los resultados de búsqueda, en una fila horizontal de ancho completo.
 *
 * La fila es una cuadrícula con el área «main» (las columnas de datos y acciones).
 * Debajo lleva el área «details», que se abre con «Ver más» y muestra el mapa del
 * recorrido y sus paradas.
 */
interface TripRowProps {
  trip: TripSearchResult;
  isPublic: boolean;
  /** Si es el viaje elegido para ver su resumen. */
  isSelected?: boolean;
  /** Elige este viaje; las salidas pasadas no se pueden elegir. */
  onSelect?: () => void;
}

export function TripRow({ trip, isPublic, isSelected = false, onSelect }: TripRowProps) {
  const past = isTripPast(trip);
  const selectable = Boolean(onSelect) && !past;
  const departure = getDepartureParts(trip.departureAt);
  const arrival = getApproximateArrival(departure.time, trip.durationMinutes);
  const lowestFare = getLowestFare(trip.fares);
  const seatsQuery = `origen=${trip.originCityId}&destino=${trip.destinationCityId}`;
  const seatSelectionPath = getSeatSelectionPath(trip);
  const [showDetails, setShowDetails] = useState(false);
  const detailsId = `trip-details-${trip.tripId}`;

  return (
    <article
      className={`passenger-trip-row${past ? ' passenger-trip-row--past' : ''}${
        selectable ? ' passenger-trip-row--selectable' : ''
      }${isSelected ? ' passenger-trip-row--selected' : ''}`}
      aria-label={`Viaje de ${trip.originCityName} a ${trip.destinationCityName}, salida ${departure.time}`}
      onClick={(event) => {
        // Un clic en la fila la elige, salvo en sus enlaces, botones y controles.
        if (!selectable || (event.target as HTMLElement).closest('a, button, input, label')) {
          return;
        }
        onSelect?.();
      }}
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
              {onSelect && (
                <label className="passenger-trip-row__select">
                  <input
                    type="radio"
                    name="selected-trip"
                    checked={isSelected}
                    onChange={onSelect}
                  />
                  {isSelected ? 'Viaje elegido' : 'Elegir este viaje'}
                </label>
              )}
              <Link
                to={isPublic ? `/viajes/${trip.tripId}/asientos?${seatsQuery}` : seatSelectionPath}
                className="passenger-trip-row__button passenger-trip-row__button--primary"
              >
                {isPublic ? 'Ver asientos y tarifas' : 'Comprar / Reservar boleto'}
              </Link>
              {isPublic && <ReserveTripLink seatSelectionPath={seatSelectionPath} />}
            </>
          )}
          <button
            type="button"
            className="passenger-trip-row__button passenger-trip-row__button--secondary"
            aria-expanded={showDetails}
            aria-controls={detailsId}
            onClick={() => setShowDetails((value) => !value)}
          >
            {showDetails ? 'Ver menos' : 'Ver más'}
          </button>
        </div>
      </div>

      {showDetails && (
        <div className="passenger-trip-row__details passenger-trip-details" id={detailsId}>
          <TripRouteDetails tripId={trip.tripId} isPublic={isPublic} />
        </div>
      )}
    </article>
  );
}
