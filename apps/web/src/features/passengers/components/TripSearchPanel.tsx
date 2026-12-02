import { useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  HISTORICAL_LOCATION_GROUP,
  normalizeGeographicSearch,
  PassengerLocationFilter,
  type PassengerCanton,
} from './PassengerLocationFilter';
import {
  getTripCities,
  searchPassengerTrips,
  type TripCity,
  type TripSearchResult,
} from '../services/trip.service';
import { TripRow } from './TripRow';
import { TripSummary } from './TripSummary';
import '../pages/PassengerDashboardPage.css';

/** Máximo de días hacia adelante que acepta la búsqueda (igual que MAX_SEARCH_DAYS_AHEAD en la API). */
const MAX_SEARCH_DAYS_AHEAD = 90;

/** Ancho mínimo de los resultados para mostrar el resumen a la derecha de la lista. */
const SUMMARY_SIDE_BY_SIDE_MIN_WIDTH = 900;

function getEcuadorDateString(date: Date): string {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: 'America/Guayaquil',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(date);

  const year = parts.find((part) => part.type === 'year')?.value ?? '';
  const month = parts.find((part) => part.type === 'month')?.value ?? '';
  const day = parts.find((part) => part.type === 'day')?.value ?? '';

  return `${year}-${month}-${day}`;
}

/** Suma días a una fecha AAAA-MM-DD sin depender de la zona horaria del navegador. */
function addDaysToDateString(dateString: string, days: number): string {
  const date = new Date(`${dateString}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

/** Ej.: «martes, 2 de diciembre de 2026». */
function formatLongDate(dateString: string): string {
  return new Intl.DateTimeFormat('es-EC', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(new Date(`${dateString}T12:00:00Z`));
}

/** Buscador de viajes (origen, destino y fecha) con sus resultados. */
export function TripSearchPanel({ isPublic = false }: { isPublic?: boolean }) {
  const [searchParams] = useSearchParams();
  const selectedRouteId = Number(searchParams.get('route_id'));
  const routeId =
    Number.isSafeInteger(selectedRouteId) && selectedRouteId > 0 ? selectedRouteId : undefined;
  const [cities, setCities] = useState<TripCity[]>([]);
  const [trips, setTrips] = useState<TripSearchResult[]>([]);

  const [isLoadingCities, setIsLoadingCities] = useState(true);
  const [isLoadingTrips, setIsLoadingTrips] = useState(true);
  const [citiesError, setCitiesError] = useState<string | null>(null);
  const [tripsError, setTripsError] = useState<string | null>(null);

  const today = useMemo(() => getEcuadorDateString(new Date()), []);
  const maxDate = useMemo(() => addDaysToDateString(today, MAX_SEARCH_DAYS_AHEAD), [today]);
  const [selectedDate, setSelectedDate] = useState(today);
  // Viaje elegido para ver su resumen; se ignora si ya no está en los resultados.
  const [selectedTripId, setSelectedTripId] = useState<number | null>(null);
  const selectedTrip = trips.find((trip) => trip.tripId === selectedTripId) ?? null;
  // En anchos angostos el resumen va debajo de la lista y se ofrece una barra inferior.
  const [resultsArea, setResultsArea] = useState<HTMLDivElement | null>(null);
  const [isSummaryStacked, setIsSummaryStacked] = useState(false);

  useEffect(() => {
    if (!resultsArea) return;
    const observer = new ResizeObserver(([entry]) => {
      // Mismo umbral que la consulta @container trip-results del CSS.
      setIsSummaryStacked(entry.contentRect.width < SUMMARY_SIDE_BY_SIDE_MIN_WIDTH);
    });
    observer.observe(resultsArea);
    return () => observer.disconnect();
  }, [resultsArea]);
  const [routeDateWasChanged, setRouteDateWasChanged] = useState(false);
  // El campo de fecha permite escribir a mano: solo se consulta si la fecha está en el rango.
  const isDateInRange = selectedDate >= today && selectedDate <= maxDate;
  const [originCityId, setOriginCityId] = useState('');
  const [destinationCityId, setDestinationCityId] = useState('');
  const [originProvince, setOriginProvince] = useState('');
  const [originCanton, setOriginCanton] = useState('');
  const [originSearch, setOriginSearch] = useState('');
  const [destinationProvince, setDestinationProvince] = useState('');
  const [destinationCanton, setDestinationCanton] = useState('');
  const [destinationSearch, setDestinationSearch] = useState('');

  const provinces = useMemo(
    () =>
      [...new Set(cities.map((city) => city.province))].sort((a, b) => a.localeCompare(b, 'es')),
    [cities],
  );
  const cantons = useMemo(() => {
    const options = new Map<string, PassengerCanton>();
    for (const city of cities) {
      if (!city.canton) continue;
      const key = `${city.province}:${city.canton}`;
      options.set(key, { id: key, name: city.canton, province: city.province });
    }
    return [...options.values()].sort(
      (left, right) =>
        left.province.localeCompare(right.province, 'es') ||
        left.name.localeCompare(right.name, 'es'),
    );
  }, [cities]);
  const selectableCities = useMemo(() => {
    const knownCantons = new Set(
      cantons.map(
        (canton) =>
          `${normalizeGeographicSearch(canton.province)}:${normalizeGeographicSearch(canton.name)}`,
      ),
    );
    return cities.map((city) => ({
      ...city,
      parentCanton: city.canton
        ? city.canton
        : knownCantons.has(
              `${normalizeGeographicSearch(city.province)}:${normalizeGeographicSearch(city.name)}`,
            )
          ? city.name
          : HISTORICAL_LOCATION_GROUP,
      isHistorical: !city.canton,
    }));
  }, [cantons, cities]);

  // Cargar la lista de ciudades
  useEffect(() => {
    let active = true;

    getTripCities(isPublic)
      .then((citiesData) => {
        if (active) setCities(citiesData);
      })
      .catch((err) => {
        if (active) {
          setCitiesError(err instanceof Error ? err.message : 'Error al cargar las localidades.');
        }
      })
      .finally(() => {
        if (active) setIsLoadingCities(false);
      });

    return () => {
      active = false;
    };
  }, [isPublic]);

  // Cargar los viajes de la fecha elegida (incluye las salidas de hoy que ya pasaron para bloquearlas)
  useEffect(() => {
    if (!isDateInRange) return;
    let active = true;

    async function loadTrips() {
      setIsLoadingTrips(true);
      setTripsError(null);

      try {
        const results = await searchPassengerTrips(
          {
            travelDate:
              isPublic && routeId !== undefined && !routeDateWasChanged ? undefined : selectedDate,
            includePast: true,
            originCityId: originCityId ? Number(originCityId) : undefined,
            destinationCityId: destinationCityId ? Number(destinationCityId) : undefined,
            routeId,
          },
          isPublic,
        );

        if (active) {
          setTrips(results);
        }
      } catch (err) {
        if (active) {
          setTrips([]);
          setTripsError(
            err instanceof Error ? err.message : 'Error al consultar las rutas disponibles.',
          );
        }
      } finally {
        if (active) {
          setIsLoadingTrips(false);
        }
      }
    }

    void loadTrips();
    return () => {
      active = false;
    };
  }, [
    selectedDate,
    isDateInRange,
    originCityId,
    destinationCityId,
    routeId,
    routeDateWasChanged,
    isPublic,
  ]);

  return (
    <section className="passenger-dashboard__routes-section" aria-labelledby="routes-heading">
      <div className="passenger-dashboard__routes-header">
        <div>
          <h2 id="routes-heading">Rutas y salidas disponibles</h2>
          <p>
            Elige en el calendario el día que deseas viajar. Las rutas cuya salida ya ocurrió se
            muestran bloqueadas automáticamente.
          </p>
        </div>

        <div className="passenger-dashboard__city-filters">
          <PassengerLocationFilter
            classPrefix="passenger-dashboard"
            label="Origen"
            provinces={provinces}
            cantons={cantons}
            locations={selectableCities}
            province={originProvince}
            canton={originCanton}
            search={originSearch}
            value={originCityId}
            excludedCityId={destinationCityId}
            disabled={isLoadingCities || (isDateInRange && isLoadingTrips) || Boolean(citiesError)}
            onProvinceChange={(value) => {
              setOriginProvince(value);
              setOriginCanton('');
              setOriginSearch('');
              setOriginCityId('');
            }}
            onCantonChange={(value) => {
              setOriginCanton(value);
              setOriginSearch('');
              setOriginCityId('');
            }}
            onSearchChange={(value) => {
              setOriginSearch(value);
              setOriginCityId('');
            }}
            onValueChange={(value) => {
              setOriginCityId(value);
              if (value && value === destinationCityId) setDestinationCityId('');
            }}
          />
          <PassengerLocationFilter
            classPrefix="passenger-dashboard"
            label="Destino"
            provinces={provinces}
            cantons={cantons}
            locations={selectableCities}
            province={destinationProvince}
            canton={destinationCanton}
            search={destinationSearch}
            value={destinationCityId}
            excludedCityId={originCityId}
            disabled={isLoadingCities || (isDateInRange && isLoadingTrips) || Boolean(citiesError)}
            onProvinceChange={(value) => {
              setDestinationProvince(value);
              setDestinationCanton('');
              setDestinationSearch('');
              setDestinationCityId('');
            }}
            onCantonChange={(value) => {
              setDestinationCanton(value);
              setDestinationSearch('');
              setDestinationCityId('');
            }}
            onSearchChange={(value) => {
              setDestinationSearch(value);
              setDestinationCityId('');
            }}
            onValueChange={(value) => {
              setDestinationCityId(value);
              if (value && value === originCityId) setOriginCityId('');
            }}
          />
          {citiesError && (
            <p role="alert" className="passenger-dashboard__error">
              No se pudieron cargar las localidades: {citiesError}
            </p>
          )}
        </div>
      </div>

      {/* Calendario para elegir la fecha del viaje */}
      <div className="passenger-dashboard__date-picker">
        <label htmlFor="trip-search-date" className="passenger-dashboard__date-title">
          Fecha del viaje
        </label>
        <div className="passenger-dashboard__date-controls">
          <button
            type="button"
            className="passenger-dashboard__date-step"
            aria-label="Día anterior"
            disabled={!isDateInRange || selectedDate <= today}
            onClick={() => {
              setRouteDateWasChanged(true);
              setSelectedDate(addDaysToDateString(selectedDate, -1));
            }}
          >
            ‹
          </button>
          <input
            id="trip-search-date"
            type="date"
            className="passenger-dashboard__date-input"
            min={today}
            max={maxDate}
            value={selectedDate}
            onChange={(event) => {
              setRouteDateWasChanged(true);
              setSelectedDate(event.target.value);
            }}
          />
          <button
            type="button"
            className="passenger-dashboard__date-step"
            aria-label="Día siguiente"
            disabled={!isDateInRange || selectedDate >= maxDate}
            onClick={() => {
              setRouteDateWasChanged(true);
              setSelectedDate(addDaysToDateString(selectedDate, 1));
            }}
          >
            ›
          </button>
        </div>
        {isDateInRange ? (
          <p className="passenger-dashboard__date-summary">
            {isPublic && routeId !== undefined && !routeDateWasChanged
              ? 'Próximos 7 días'
              : formatLongDate(selectedDate)}
          </p>
        ) : (
          <p role="alert" className="passenger-dashboard__error">
            Elige una fecha entre hoy y el {formatLongDate(maxDate)}.
          </p>
        )}
      </div>

      {/* Mensaje de carga o error */}
      {isDateInRange && isLoadingTrips && (
        <p role="status" className="passenger-dashboard__loading">
          Consultando rutas y horarios disponibles...
        </p>
      )}

      {isDateInRange && tripsError && (
        <p role="alert" className="passenger-dashboard__error">
          {tripsError}
        </p>
      )}

      {/* Resultados: la lista de viajes y, a la derecha, el resumen del viaje elegido */}
      {isDateInRange && !isLoadingTrips && !tripsError && (
        <div className="passenger-trip-results-area" ref={setResultsArea}>
          <div
            className={`passenger-trip-results${
              trips.length > 0 ? ' passenger-trip-results--with-summary' : ''
            }`}
          >
            <div className="passenger-dashboard__trip-list passenger-trip-results__list">
              {trips.length === 0 ? (
                <div className="passenger-dashboard__empty" role="status">
                  <h3>
                    {isPublic && routeId !== undefined && !routeDateWasChanged
                      ? 'No hay viajes publicados para esta ruta en los próximos 7 días'
                      : `No hay viajes publicados para el ${formatLongDate(selectedDate)}`}
                  </h3>
                  <p>
                    {originCityId || destinationCityId
                      ? 'Prueba con otra fecha o quita los filtros de origen y destino.'
                      : 'Las cooperativas publican sus salidas con anticipación. Prueba con otra fecha.'}
                  </p>
                </div>
              ) : (
                trips.map((trip) => (
                  <TripRow
                    key={trip.tripId}
                    trip={trip}
                    isPublic={isPublic}
                    isSelected={trip.tripId === selectedTripId}
                    onSelect={() => setSelectedTripId(trip.tripId)}
                  />
                ))
              )}
            </div>
            {trips.length > 0 && (
              <aside className="passenger-trip-results__summary" aria-label="Resumen del viaje">
                <TripSummary trip={selectedTrip} isStacked={isSummaryStacked} />
              </aside>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
