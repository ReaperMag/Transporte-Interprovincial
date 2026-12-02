export interface TripCity {
  id: number;
  name: string;
  province: string;
  canton: string | null;
}

export interface TripFare {
  seatType: string;
  price: string | number;
}

export interface TripSearchResult {
  tripId: number;
  routeId: number;
  cooperativeId: number;
  cooperativeName: string;
  originCityId: number;
  originCityName: string;
  destinationCityId: number;
  destinationCityName: string;
  departureAt: string;
  durationMinutes: number | null;
  busId: number;
  busNumber: string;
  busTemplateId: number;
  isPast?: boolean;
  totalSeats?: number;
  availableSeats?: number;
  fares: TripFare[];
}

/** Filtros opcionales: sin ninguno se listan todos los viajes disponibles. */
export interface TripSearchParams {
  originCityId?: number;
  destinationCityId?: number;
  routeId?: number;
  travelDate?: string;
  endDate?: string;
  includePast?: boolean;
}

function getErrorMessage(status: number, fallback: string): string {
  if (status === 401) {
    return 'Tu sesión ha expirado. Inicia sesión nuevamente.';
  }

  if (status === 403) {
    return 'No tienes autorización para consultar viajes.';
  }

  if (status === 422) {
    return 'Los datos de búsqueda no son válidos.';
  }

  return fallback;
}

export async function getTripCities(isPublic = false): Promise<TripCity[]> {
  const response = await fetch(`/api/v1/trips/${isPublic ? 'public/cities' : 'cities'}`, {
    credentials: 'include',
  });

  if (!response.ok) {
    throw new Error(getErrorMessage(response.status, 'No se pudieron cargar las ciudades.'));
  }

  return (await response.json()) as TripCity[];
}

export async function searchPassengerTrips(
  params: TripSearchParams = {},
  isPublic = false,
): Promise<TripSearchResult[]> {
  const query = new URLSearchParams();
  if (params.originCityId) query.set('origin_city_id', String(params.originCityId));
  if (params.destinationCityId) {
    query.set('destination_city_id', String(params.destinationCityId));
  }
  if (params.routeId) query.set('route_id', String(params.routeId));
  if (params.travelDate) query.set('travel_date', params.travelDate);
  if (params.endDate) query.set('end_date', params.endDate);
  if (params.includePast !== undefined) {
    query.set('include_past', String(params.includePast));
  }

  const response = await fetch(
    `/api/v1/trips/${isPublic ? 'public/search' : 'search'}?${query.toString()}`,
    {
      credentials: 'include',
    },
  );

  if (!response.ok) {
    throw new Error(getErrorMessage(response.status, 'No se pudo realizar la búsqueda de viajes.'));
  }

  return (await response.json()) as TripSearchResult[];
}

export interface RoutePathPoint {
  cityId: number;
  name: string;
  province: string;
  order: number;
  kind: 'origin' | 'stop' | 'destination';
  minutesFromOrigin: number | null;
  distanceFromOriginKm: number | string | null;
  latitude: number | null;
  longitude: number | null;
  /** False si el punto queda fuera del tramo buscado. */
  inSegment: boolean;
}

export interface RoutePathSegment {
  fromCityId: number;
  toCityId: number;
  /** Pares [latitud, longitud] del trazo entre los dos puntos. */
  path: [number, number][];
  /** True si sigue la carretera; false si es una línea recta de respaldo. */
  isRoad: boolean;
  inSegment: boolean;
  distanceKm: number | string | null;
}

export interface TripRoutePath {
  tripId: number;
  routeId: number;
  durationMinutes: number | null;
  points: RoutePathPoint[];
  segments: RoutePathSegment[];
  bus?: {
    busId: number;
    number: string;
    plate: string;
    brand: string | null;
    model: string | null;
    year: number | null;
    origin: string | null;
    passengerCapacity: number | null;
    floors: number;
    chassisBrand: string;
    chassisNumber: string | null;
    bodyBrand: string;
    photoUrls: string[];
  } | null;
}

/** Recorrido de un viaje (origen, paradas y destino) para dibujarlo en el mapa. */
export async function getTripRoutePath(tripId: number, isPublic = false): Promise<TripRoutePath> {
  const response = await fetch(`/api/v1/trips/${isPublic ? 'public/' : ''}${tripId}/route-path`, {
    credentials: 'include',
  });

  if (!response.ok) {
    throw new Error(getErrorMessage(response.status, 'No se pudo cargar el recorrido del viaje.'));
  }

  return (await response.json()) as TripRoutePath;
}
