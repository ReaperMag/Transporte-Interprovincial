import type { RoutePathPoint, TripSearchResult } from '../services/trip.service';

export interface DepartureParts {
  date: string;
  time: string;
}

/** Separa la salida en fecha (dd/mm/aaaa) y hora (hh:mm), en la hora de Ecuador. */
export function getDepartureParts(value: string): DepartureParts {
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

export function formatDuration(minutes: number | null): string {
  if (minutes === null) return 'No especificada';
  const hours = Math.floor(minutes / 60);
  const remaining = minutes % 60;
  if (hours === 0) return `${remaining} min`;
  return remaining > 0 ? `${hours} h ${remaining} min` : `${hours} h`;
}

export function formatPrice(value: string | number): string {
  return new Intl.NumberFormat('es-EC', {
    style: 'currency',
    currency: 'USD',
  }).format(Number(value));
}

export function isTripPast(trip: TripSearchResult): boolean {
  if (trip.isPast !== undefined) return trip.isPast;
  const parsed = new Date(trip.departureAt).getTime();
  return !Number.isNaN(parsed) && parsed <= Date.now();
}

/**
 * Hora de llegada aproximada (hh:mm) a partir de la hora de salida y la duración de la
 * ruta. Indica cuántos días después llega si el viaje pasa la medianoche.
 */
export function getApproximateArrival(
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
export function getLowestFare(fares: TripSearchResult['fares']): number | null {
  const prices = fares.map((fare) => Number(fare.price)).filter((price) => !Number.isNaN(price));
  return prices.length > 0 ? Math.min(...prices) : null;
}

/** Nivel de disponibilidad para colorear los asientos libres. */
export function getSeatLevel(availableSeats: number): 'low' | 'medium' | 'high' {
  if (availableSeats <= 5) return 'low';
  if (availableSeats <= 15) return 'medium';
  return 'high';
}

/**
 * Ruta de la selección de asientos del pasajero para un viaje. Es la única forma de
 * `returnTo` que acepta el inicio de sesión, así que no lleva más parámetros.
 */
export function getSeatSelectionPath(
  trip: TripSearchResult,
  seatSelections?: ReadonlyArray<{ seatType: string; quantity: number }>,
): string {
  const params = new URLSearchParams({
    origen: String(trip.originCityId),
    destino: String(trip.destinationCityId),
  });
  if (seatSelections && seatSelections.length > 0) {
    params.set(
      'seleccion',
      seatSelections
        .filter((selection) => selection.quantity > 0)
        .map((selection) => `${selection.seatType}:${selection.quantity}`)
        .join(','),
    );
  }
  return `/pasajero/viajes/${trip.tripId}/asientos?${params.toString()}`;
}

export type MappablePoint = RoutePathPoint & { latitude: number; longitude: number };

/** Indica si un punto del recorrido tiene coordenadas para dibujarlo en el mapa. */
export function hasCoordinates(point: RoutePathPoint): point is MappablePoint {
  return point.latitude !== null && point.longitude !== null;
}
