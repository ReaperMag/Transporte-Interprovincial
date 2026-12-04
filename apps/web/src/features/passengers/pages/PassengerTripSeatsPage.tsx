import { useEffect, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { BusSeatMap } from '../../buses/components/BusSeatMap';
import '../../buses/components/TransportTheme.css';
import type { BusTemplate } from '../../buses/types/busTemplate.types';
import { getPassengerProfile, type PassengerProfile } from '../services/passenger.service';
import { getTripSeats, type TripSeatsResponse } from '../services/trip-seats.service';
import './PassengerTripSeatsPage.css';
import {
  createPassengerReservation,
  ReservationRequestError,
  type PassengerCategory,
  type ReservationCreate,
  type ReservationRead,
} from '../services/reservation.service';
import {
  getPassengerPaymentMethods,
  type OnlinePaymentMethod,
  type PaymentInfo,
} from '../services/payment.service';
import {
  cedulaError,
  cleanName,
  cleanPhone,
  emailError,
  nameError,
  onlyDigits,
  phoneError,
} from '../../../shared/utils/validation';
import './PassengerTripSearchPage.css';

interface PassengerForm {
  idNumber: string;
  firstName: string;
  lastName: string;
  birthDate: string;
  phone: string;
  email: string;
  category: PassengerCategory;
}

const emptyPassenger: PassengerForm = {
  idNumber: '',
  firstName: '',
  lastName: '',
  birthDate: '',
  phone: '',
  email: '',
  category: 'regular',
};

function formatMoney(value: string | number): string {
  return new Intl.NumberFormat('es-EC', {
    style: 'currency',
    currency: 'USD',
  }).format(Number(value));
}

function formatDate(value: string): string {
  return new Date(value).toLocaleString('es-EC', {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: 'America/Guayaquil',
  });
}

function formatPassengerCategory(category: PassengerCategory): string {
  switch (category) {
    case 'minor':
      return 'Menor de edad';
    case 'senior':
      return 'Tercera edad';
    case 'disability':
      return 'Discapacidad';
    default:
      return 'Regular';
  }
}

interface SeatSelectionRequest {
  seatType: string;
  quantity: number;
}

function parseSeatSelections(value: string | null): SeatSelectionRequest[] {
  if (!value) return [];
  const counts = new Map<string, number>();
  for (const item of value.split(',')) {
    const [rawSeatType, rawQuantity] = item.split(':');
    const seatType = rawSeatType?.trim().toLowerCase();
    const quantity = Number(rawQuantity);
    if (
      (seatType === 'normal' || seatType === 'vip') &&
      Number.isInteger(quantity) &&
      quantity > 0
    ) {
      counts.set(seatType, Math.min(10, (counts.get(seatType) ?? 0) + quantity));
    }
  }
  return [...counts].map(([seatType, quantity]) => ({ seatType, quantity }));
}

export function PassengerTripSeatsPage() {
  const { tripId: tripIdParam } = useParams<{ tripId: string }>();
  const [searchParams] = useSearchParams();

  const tripId = Number(tripIdParam);
  const initialOriginCityId = Number(searchParams.get('origen'));
  const initialDestinationCityId = Number(searchParams.get('destino'));
  const [originCityId, setOriginCityId] = useState(initialOriginCityId);
  const [destinationCityId, setDestinationCityId] = useState(initialDestinationCityId);

  const validTrip =
    Number.isSafeInteger(tripId) &&
    tripId > 0 &&
    Number.isSafeInteger(originCityId) &&
    originCityId > 0 &&
    Number.isSafeInteger(destinationCityId) &&
    destinationCityId > 0 &&
    originCityId !== destinationCityId;

  const [availability, setAvailability] = useState<TripSeatsResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [selectedSeatIds, setSelectedSeatIds] = useState<ReadonlySet<number>>(
    () => new Set<number>(),
  );

  const [passengerForms, setPassengerForms] = useState<Record<number, PassengerForm>>({});

  const [submitting, setSubmitting] = useState(false);
  const [selectedFloor, setSelectedFloor] = useState(1);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [reservation, setReservation] = useState<ReservationRead | null>(null);
  const [isPurchased, setIsPurchased] = useState(false);
  const [paymentMethod, setPaymentMethod] = useState<OnlinePaymentMethod | ''>('');
  const [paymentInfo, setPaymentInfo] = useState<PaymentInfo | null>(null);
  const [paymentInfoError, setPaymentInfoError] = useState<string | null>(null);
  const [showPaymentDetails, setShowPaymentDetails] = useState(false);
  // Perfil de la cuenta para ofrecer «Usar mis datos». Si no se puede cargar, no se ofrece.
  const [profile, setProfile] = useState<PassengerProfile | null>(null);

  // Consultar los asientos del viaje.
  useEffect(() => {
    if (!validTrip) return;

    let active = true;

    async function loadSeats() {
      setLoading(true);
      setError(null);
      setAvailability(null);
      setSelectedSeatIds(new Set<number>());
      setPassengerForms({});
      setSubmitError(null);
      setReservation(null);
      setIsPurchased(false);
      setPaymentMethod('');
      setShowPaymentDetails(false);

      try {
        const result = await getTripSeats(tripId, originCityId, destinationCityId);

        if (active) {
          setAvailability(result);
        }
      } catch (err) {
        if (active) {
          setError(
            err instanceof Error ? err.message : 'Ocurrió un error al consultar los asientos.',
          );
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }

    void loadSeats();

    return () => {
      active = false;
    };
  }, [validTrip, tripId, originCityId, destinationCityId]);

  useEffect(() => {
    let active = true;
    void getPassengerProfile()
      .then((result) => {
        if (active) setProfile(result.hasPassengerProfile ? result : null);
      })
      .catch(() => {
        // El formulario se puede llenar a mano, así que no se muestra ningún error.
      });
    return () => {
      active = false;
    };
  }, []);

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

  // Evitar mostrar datos de un viaje diferente.
  const currentAvailability =
    availability?.tripId === tripId &&
    availability.originCityId === originCityId &&
    availability.destinationCityId === destinationCityId
      ? availability
      : null;

  const availableCount = currentAvailability?.seats.filter((seat) => seat.isAvailable).length ?? 0;

  const floors = currentAvailability
    ? [...new Set(currentAvailability.seats.map((seat) => seat.floor))].sort((a, b) => a - b)
    : [];

  // El mapa visual del bus usa la misma forma que las plantillas de la cooperativa.
  const busLayout: BusTemplate = {
    id: `viaje-${tripId}`,
    name: `Bus del viaje ${tripId}`,
    floors: Math.max(1, floors.length),
    hasBathroom: false,
    rows: currentAvailability?.rows ?? 1,
    columns: currentAvailability?.columns ?? 1,
    seats: (currentAvailability?.seats ?? []).map((seat) => ({
      id: String(seat.seatId),
      number: seat.number,
      floor: floors.indexOf(seat.floor) + 1,
      row: seat.row,
      column: seat.column,
      seatType: seat.seatType === 'vip' ? 'vip' : 'normal',
    })),
  };
  const visibleFloor = Math.min(selectedFloor, busLayout.floors);
  const selectedLayoutIds = new Set([...selectedSeatIds].map(String));
  const unavailableLayoutIds = new Set(
    (currentAvailability?.seats ?? [])
      .filter((seat) => !seat.isAvailable)
      .map((seat) => String(seat.seatId)),
  );

  const selectedSeats = currentAvailability
    ? currentAvailability.seats.filter(
        (seat) => seat.isAvailable && selectedSeatIds.has(seat.seatId),
      )
    : [];
  const requestedSelections = parseSeatSelections(searchParams.get('seleccion'));
  const requestedTotal = requestedSelections.reduce(
    (sum, selection) => sum + selection.quantity,
    0,
  );
  const requestedCounts = new Map(
    requestedSelections.map((selection) => [selection.seatType, selection.quantity]),
  );
  const selectedCounts = selectedSeats.reduce<Record<string, number>>((counts, seat) => {
    counts[seat.seatType] = (counts[seat.seatType] ?? 0) + 1;
    return counts;
  }, {});
  const selectedTicketSummary = selectedSeats.map((seat) => {
    const passenger = passengerForms[seat.seatId] ?? emptyPassenger;
    const fare = currentAvailability?.fares.find((item) => item.seatType === seat.seatType);
    const basePrice = fare ? Number(fare.price) : 0;
    const hasDiscount = passenger.category !== 'regular';
    const estimatedPrice = hasDiscount ? basePrice * 0.5 : basePrice;
    return { seat, passenger, basePrice, estimatedPrice };
  });
  const estimatedTotal = selectedTicketSummary.reduce(
    (total, item) => total + item.estimatedPrice,
    0,
  );
  const selectionComplete =
    requestedTotal > 0 &&
    selectedSeats.length === requestedTotal &&
    requestedSelections.every(
      (selection) => (selectedCounts[selection.seatType] ?? 0) === selection.quantity,
    );

  // Seleccionar o deseleccionar un asiento.
  function handleSeatClick(seatId: number) {
    if (submitting || reservation) return;

    const seat = currentAvailability?.seats.find((item) => item.seatId === seatId);

    if (!seat || !seat.isAvailable) return;

    setSelectedSeatIds((current) => {
      const next = new Set(current);

      if (next.has(seatId)) {
        next.delete(seatId);
        setPassengerForms((forms) => {
          const updated = { ...forms };
          delete updated[seatId];
          return updated;
        });
      } else if (
        next.size < 10 &&
        (!requestedTotal ||
          (next.size < requestedTotal &&
            (requestedCounts.get(seat.seatType) ?? 0) >
              [...next].filter((selectedId) => {
                const selected = currentAvailability?.seats.find(
                  (item) => item.seatId === selectedId,
                );
                return selected?.seatType === seat.seatType;
              }).length))
      ) {
        next.add(seatId);
      }

      return next;
    });

    setSubmitError(null);
  }

  // Actualizar los datos de un pasajero.
  function updatePassengerField<K extends keyof PassengerForm>(
    seatId: number,
    field: K,
    value: PassengerForm[K],
  ) {
    setPassengerForms((current) => ({
      ...current,
      [seatId]: {
        ...(current[seatId] ?? emptyPassenger),
        [field]: value,
      },
    }));
  }

  // Asiento donde ya están los datos de la cuenta; solo se pueden usar en uno.
  const ownerSeat = profile?.idNumber
    ? selectedSeats.find(
        (seat) => (passengerForms[seat.seatId]?.idNumber ?? '') === profile.idNumber,
      )
    : undefined;

  // Cargar los datos de la cuenta en el formulario de un asiento.
  function fillFromProfile(seatId: number) {
    if (!profile) return;

    const current = passengerForms[seatId] ?? emptyPassenger;
    const hasTypedData = [
      current.idNumber,
      current.firstName,
      current.lastName,
      current.birthDate,
      current.phone,
      current.email,
    ].some((value) => value.trim() !== '');
    if (
      hasTypedData &&
      !window.confirm('Se reemplazarán los datos escritos en este asiento. ¿Continuar?')
    ) {
      return;
    }

    const categories: PassengerCategory[] = ['regular', 'minor', 'senior', 'disability'];
    const profileCategory = categories.find((category) => category === profile.category);

    setPassengerForms((forms) => ({
      ...forms,
      [seatId]: {
        idNumber: profile.idNumber ?? '',
        firstName: profile.firstName ?? '',
        lastName: profile.lastName ?? '',
        // Si el perfil no tiene estos datos, se conserva lo que ya estaba escrito.
        birthDate: profile.birthDate ?? current.birthDate,
        phone: profile.phone ?? current.phone,
        email: profile.email,
        category: profileCategory ?? 'regular',
      },
    }));
    setSubmitError(null);
  }

  // Procesar reserva o compra directa del boleto.
  async function handleProcessReservation(mode: 'reserve' | 'buy') {
    if (!currentAvailability || submitting || reservation) return;

    setSubmitError(null);
    if (mode === 'buy' && !paymentMethod) {
      setSubmitError('Selecciona depósito o transferencia para continuar con la compra.');
      return;
    }
    if (mode === 'buy' && !paymentInfo) {
      setSubmitError(paymentInfoError ?? 'Espera a que se carguen los datos de pago.');
      return;
    }

    if (selectedSeats.length < 1 || selectedSeats.length > 10) {
      setSubmitError('Debes seleccionar entre 1 y 10 asientos.');
      return;
    }
    if (
      requestedTotal > 0 &&
      (!selectionComplete ||
        requestedSelections.some(
          (selection) =>
            (selectedCounts[selection.seatType] ?? 0) !== selection.quantity,
        ))
    ) {
      setSubmitError('Completa exactamente las cantidades elegidas para cada tipo de asiento.');
      return;
    }

    const usedIds = new Set<string>();

    for (const seat of selectedSeats) {
      const passenger = passengerForms[seat.seatId] ?? emptyPassenger;

      const idNumber = passenger.idNumber.trim();
      const firstName = passenger.firstName.trim();
      const lastName = passenger.lastName.trim();

      const validationError =
        cedulaError(idNumber) ??
        nameError(firstName) ??
        nameError(lastName) ??
        phoneError(passenger.phone) ??
        emailError(passenger.email, false);
      if (validationError) {
        setSubmitError(`Asiento ${seat.number}: ${validationError}`);
        return;
      }

      const normalizedId = idNumber.toUpperCase();

      if (usedIds.has(normalizedId)) {
        setSubmitError('No puedes registrar la misma identificación en dos asientos.');
        return;
      }

      usedIds.add(normalizedId);
    }

    const selectedPaymentMethod: OnlinePaymentMethod | undefined =
      mode === 'buy' && paymentMethod ? paymentMethod : undefined;
    const payload: ReservationCreate = {
      tripId,
      originCityId,
      destinationCityId,
      ...(requestedSelections.length > 0
        ? { seatSelections: requestedSelections as { seatType: 'normal' | 'vip'; quantity: number }[] }
        : {}),
      ...(selectedPaymentMethod ? { paymentMethod: selectedPaymentMethod } : {}),
      seats: selectedSeats.map((seat) => {
        const passenger = passengerForms[seat.seatId] ?? emptyPassenger;

        return {
          seatId: seat.seatId,
          passenger: {
            idNumber: passenger.idNumber.trim(),
            firstName: passenger.firstName.trim(),
            lastName: passenger.lastName.trim(),
            birthDate: passenger.birthDate || null,
            phone: passenger.phone.trim() || null,
            email: passenger.email.trim() || null,
            category: passenger.category,
          },
        };
      }),
    };

    setSubmitting(true);

    try {
      const createdReservation = await createPassengerReservation(payload);

      if (mode === 'buy') {
        setReservation(createdReservation);
        setIsPurchased(true);
        setShowPaymentDetails(true);
      } else {
        setReservation(createdReservation);
        setIsPurchased(false);
      }
    } catch (err) {
      if (err instanceof ReservationRequestError && err.status === 409) {
        setSelectedSeatIds(new Set<number>());
        setPassengerForms({});
        setAvailability(null);

        try {
          const updatedSeats = await getTripSeats(tripId, originCityId, destinationCityId);
          setAvailability(updatedSeats);
        } catch {
          setError('No se pudo actualizar la disponibilidad. Vuelve a buscar el viaje.');
        }
      }

      setSubmitError(
        err instanceof Error ? err.message : 'Ocurrió un error al procesar tu solicitud.',
      );
    } finally {
      setSubmitting(false);
    }
  }

  if (!validTrip) {
    return (
      <section className="passenger-trip-search">
        <h1>Viaje no válido</h1>
        <p>No se recibió la información necesaria del viaje.</p>
        <Link to="/pasajero">Volver a buscar viajes</Link>
      </section>
    );
  }

  return (
    <section className="passenger-trip-search">
      <header className="passenger-trip-search__header">
        <p className="passenger-trip-search__eyebrow">TU VIAJE</p>
        <h1>Seleccionar asientos</h1>
        <p>Elige tus asientos e ingresa los datos de cada pasajero.</p>
      </header>

      <Link to="/pasajero">Volver a buscar viajes</Link>

      {loading && <p role="status">Cargando asientos del viaje...</p>}

      {error && (
        <p role="alert" className="passenger-trip-search__error">
          {error}
        </p>
      )}

      {/* Confirmación de la compra o reserva */}
      {reservation && (
        <div className="passenger-trip-search__results" role="status">
          {isPurchased ? (
            <div
              style={{
                background: '#fff9e6',
                border: '1px solid #ffd566',
                borderRadius: '12px',
                padding: '24px',
                marginBottom: '20px',
              }}
            >
              <h2 style={{ color: '#79560f', margin: '0 0 10px' }}>
                Solicitud de compra registrada
              </h2>
              <p style={{ fontSize: '1rem', color: '#55421a', margin: '0 0 14px' }}>
                El asiento quedó apartado temporalmente. Realiza el pago y envía una imagen del
                comprobante; el oficinista confirmará la compra después de revisarla.
              </p>

              <div style={{ display: 'flex', gap: '12px', marginTop: '18px', flexWrap: 'wrap' }}>
                <Link
                  to={`/pasajero/reservas/${reservation.id}/pago`}
                  className="passenger-trip-search__button"
                  style={{ textDecoration: 'none', display: 'inline-block' }}
                >
                  Subir evidencia de pago
                </Link>
                <Link
                  to="/pasajero/reservas"
                  className="passenger-trip-search__button passenger-trip-search__button--secondary"
                  style={{ textDecoration: 'none', display: 'inline-block' }}
                >
                  Ir a Mis reservas
                </Link>
              </div>
            </div>
          ) : (
            <div
              style={{
                background: '#fff9e6',
                border: '1px solid #ffd566',
                borderRadius: '12px',
                padding: '24px',
                marginBottom: '20px',
              }}
            >
              <h2 style={{ color: '#79560f', margin: '0 0 10px' }}>
                ¡Reserva creada correctamente!
              </h2>
              <p style={{ fontSize: '0.95rem', color: '#55421a', margin: '0 0 14px' }}>
                Tus asientos han sido apartados temporalmente. Para confirmar tu viaje y emitir tus
                boletos, realiza el pago antes del vencimiento.
              </p>
              <div style={{ display: 'flex', gap: '12px', marginTop: '16px', flexWrap: 'wrap' }}>
                <Link
                  to={`/pasajero/reservas/${reservation.id}/pago`}
                  className="passenger-trip-search__button"
                  style={{ textDecoration: 'none', display: 'inline-block' }}
                >
                  Continuar al pago de la reserva
                </Link>
                <Link
                  to="/pasajero/reservas"
                  className="passenger-trip-search__button passenger-trip-search__button--secondary"
                  style={{ textDecoration: 'none', display: 'inline-block' }}
                >
                  Ir a Mis Reservas
                </Link>
              </div>
            </div>
          )}

          {showPaymentDetails && reservation && paymentInfo && (
            <div className="passenger-trip-seats__payment-overlay">
              <section
                className="passenger-trip-seats__payment-dialog"
                role="dialog"
                aria-modal="true"
                aria-labelledby="purchase-payment-title"
              >
                <button
                  type="button"
                  className="passenger-trip-seats__payment-close"
                  aria-label="Cerrar datos de pago"
                  onClick={() => setShowPaymentDetails(false)}
                >
                  ×
                </button>
                <p className="passenger-trip-seats__payment-eyebrow">RESERVA #{reservation.id}</p>
                <h2 id="purchase-payment-title">Datos para completar el pago</h2>
                <p>
                  Elegiste{' '}
                  <strong>{paymentMethod === 'deposit' ? 'depósito' : 'transferencia'}</strong>.
                  Envía el valor de <strong>{formatMoney(reservation.total)}</strong> y luego sube
                  una imagen del comprobante para que el oficinista la revise.
                </p>
                <dl className="passenger-trip-seats__payment-data">
                  <div>
                    <dt>Banco</dt>
                    <dd>{paymentInfo.bankName}</dd>
                  </div>
                  <div>
                    <dt>Tipo de cuenta</dt>
                    <dd>{paymentInfo.accountType}</dd>
                  </div>
                  <div>
                    <dt>Número de cuenta</dt>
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
                <Link
                  to={`/pasajero/reservas/${reservation.id}/pago`}
                  state={{ paymentMethod }}
                  className="passenger-trip-search__button"
                  onClick={() => setShowPaymentDetails(false)}
                >
                  Continuar para subir evidencia
                </Link>
              </section>
            </div>
          )}

          <p>
            <strong>Número de reserva:</strong> #{reservation.id}
          </p>

          <p>
            <strong>Salida:</strong> {formatDate(reservation.departureAt)}
          </p>

          {reservation.expiresAt && !isPurchased && (
            <p>
              <strong>La reserva vence:</strong> {formatDate(reservation.expiresAt)}
            </p>
          )}

          <h3>Asientos reservados</h3>

          <ul>
            {reservation.seats.map((seat) => (
              <li key={seat.seatId}>
                Asiento {seat.seatNumber} — {seat.passengerName} — {formatMoney(seat.price)}
              </li>
            ))}
          </ul>

          <h3>Total: {formatMoney(reservation.total)}</h3>

          <Link to="/pasajero">Volver a las rutas</Link>
        </div>
      )}

      {/* Distribución de los asientos */}
      {currentAvailability && !loading && !reservation && (
        <div className="passenger-trip-search__results">
          <h2>Distribución del bus</h2>

          <p>
            {currentAvailability.seats.length} asientos en total · {availableCount} disponibles
          </p>
          {currentAvailability.routeStops.length > 0 && (
            <div className="passenger-trip-seats__segment-selectors">
              <label>
                Punto de subida
                <select
                  value={originCityId}
                  onChange={(event) => {
                    const nextOrigin = Number(event.target.value);
                    setOriginCityId(nextOrigin);
                    const params = new URLSearchParams(searchParams);
                    params.set('origen', String(nextOrigin));
                    window.history.replaceState(null, '', `${window.location.pathname}?${params.toString()}`);
                    const stops = currentAvailability.routeStops;
                    const originIndex = stops.findIndex((stop) => stop.cityId === nextOrigin);
                    const destinationIndex = stops.findIndex(
                      (stop) => stop.cityId === destinationCityId,
                    );
                    if (destinationIndex <= originIndex) {
                      const nextDestination =
                        stops[Math.min(stops.length - 1, originIndex + 1)]?.cityId ?? nextOrigin;
                      setDestinationCityId(nextDestination);
                      const params = new URLSearchParams(searchParams);
                      params.set('destino', String(nextDestination));
                      window.history.replaceState(null, '', `${window.location.pathname}?${params.toString()}`);
                    }
                  }}
                >
                  {currentAvailability.routeStops.slice(0, -1).map((stop) => (
                    <option key={stop.cityId} value={stop.cityId}>
                      {stop.cityName}
                      {stop.distanceFromOriginKm !== null
                        ? ` · Km ${Number(stop.distanceFromOriginKm).toFixed(2)}`
                        : ''}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Punto de bajada
                <select
                  value={destinationCityId}
                  onChange={(event) => {
                    const nextDestination = Number(event.target.value);
                    setDestinationCityId(nextDestination);
                    const params = new URLSearchParams(searchParams);
                    params.set('destino', String(nextDestination));
                    window.history.replaceState(null, '', `${window.location.pathname}?${params.toString()}`);
                  }}
                >
                  {currentAvailability.routeStops
                    .filter(
                      (stop) =>
                        currentAvailability.routeStops.findIndex(
                          (item) => item.cityId === stop.cityId,
                        ) >
                        currentAvailability.routeStops.findIndex(
                          (item) => item.cityId === originCityId,
                        ),
                    )
                    .map((stop) => (
                      <option key={stop.cityId} value={stop.cityId}>
                        {stop.cityName}
                        {stop.distanceFromOriginKm !== null
                          ? ` · Km ${Number(stop.distanceFromOriginKm).toFixed(2)}`
                          : ''}
                      </option>
                    ))}
                </select>
              </label>
            </div>
          )}

          <div className="passenger-trip-seats__legend" aria-label="Significado de los colores">
            <span className="passenger-trip-seats__legend-item">
              <i className="passenger-trip-seats__swatch" /> Libre
            </span>
            <span className="passenger-trip-seats__legend-item">
              <i className="passenger-trip-seats__swatch passenger-trip-seats__swatch--vip" /> VIP
            </span>
            <span className="passenger-trip-seats__legend-item">
              <i className="passenger-trip-seats__swatch passenger-trip-seats__swatch--selected" />{' '}
              Elegido
            </span>
            <span className="passenger-trip-seats__legend-item">
              <i className="passenger-trip-seats__swatch passenger-trip-seats__swatch--unavailable" />{' '}
              Ocupado
            </span>
            {selectedSeatIds.size >= 10 && (
              <span className="passenger-trip-seats__legend-item">
                <i className="passenger-trip-seats__swatch passenger-trip-seats__swatch--blocked" />{' '}
                No elegible (máximo alcanzado)
              </span>
            )}
          </div>

          <BusSeatMap
            template={busLayout}
            selectedFloor={visibleFloor}
            selectedSeatIds={selectedLayoutIds}
            unavailableSeatIds={unavailableLayoutIds}
            isSeatDisabled={(seat) => {
              if (submitting || Boolean(reservation)) return true;
              if (selectedSeatIds.size >= 10) return true;
              if (!requestedTotal) return false;
              if (selectionComplete) return true;
              const seatType = seat.seatType === 'vip' ? 'vip' : 'normal';
              const requested = requestedCounts.get(seatType) ?? 0;
              return requested <= 0 || (selectedCounts[seatType] ?? 0) >= requested;
            }}
            disabledSeatTitle={
              selectedSeatIds.size >= 10
                ? 'Ya elegiste el máximo de 10 asientos'
                : selectionComplete
                  ? 'Completaste la selección. Haz clic en un asiento seleccionado para quitarlo.'
                  : requestedTotal
                    ? 'Este asiento no corresponde a las cantidades elegidas.'
                    : undefined
            }
            onFloorChange={setSelectedFloor}
            onToggleSeat={(seat) => handleSeatClick(Number(seat.id))}
          />

          {currentAvailability.seats.length === 0 && (
            <p>No hay asientos configurados para este viaje.</p>
          )}

          {/* Resumen de selección */}
          {currentAvailability.seats.length > 0 && (
            <div style={{ marginTop: '1.5rem' }} aria-live="polite">
              <h3>Tu selección</h3>

              {requestedTotal > 0 ? (
                <p>
                  {selectedSeats.length} de {requestedTotal} asientos solicitados.
                  {requestedSelections.map((selection) => (
                    <span key={selection.seatType}>
                      {' '}
                      · {selectedCounts[selection.seatType] ?? 0}/{selection.quantity}{' '}
                      {selection.seatType === 'vip' ? 'VIP' : 'normal'}
                    </span>
                  ))}
                </p>
              ) : (
                <p>{selectedSeats.length} de 10 asientos como máximo.</p>
              )}

              {selectedSeats.length > 0 ? (
                <ul>
                  {selectedSeats.map((seat) => (
                    <li key={seat.seatId}>
                      Asiento {seat.number} · Piso {seat.floor}
                    </li>
                  ))}
                </ul>
              ) : (
                <p>Selecciona uno o varios asientos disponibles.</p>
              )}
            </div>
          )}

          {/* Formulario de pasajeros */}
          {selectedSeats.length > 0 && (
            <form
              onSubmit={(event) => {
                event.preventDefault();
              }}
              style={{ marginTop: '2rem' }}
            >
              <h2>Datos de los pasajeros</h2>

              <p>Completa los datos de cada persona que ocupará los asientos seleccionados.</p>

              {selectedSeats.map((seat) => {
                const passenger = passengerForms[seat.seatId] ?? emptyPassenger;

                return (
                  <fieldset
                    key={seat.seatId}
                    disabled={submitting}
                    style={{
                      border: '1px solid #d1d5db',
                      borderRadius: '10px',
                      padding: '1.25rem',
                      marginTop: '1rem',
                    }}
                  >
                    <legend>
                      <strong>
                        Pasajero del asiento {seat.number} · Piso {seat.floor}
                      </strong>
                    </legend>

                    {profile && (
                      <div className="passenger-trip-seats__profile-fill">
                        <button
                          type="button"
                          className="passenger-trip-seats__use-profile"
                          disabled={Boolean(reservation) || Boolean(ownerSeat)}
                          onClick={() => fillFromProfile(seat.seatId)}
                        >
                          Usar mis datos
                        </button>
                        {ownerSeat?.seatId === seat.seatId && (
                          <span className="passenger-trip-seats__profile-hint">
                            Tus datos están cargados en este asiento.
                          </span>
                        )}
                        {ownerSeat && ownerSeat.seatId !== seat.seatId && (
                          <span className="passenger-trip-seats__profile-hint">
                            Ya usaste tus datos en el asiento {ownerSeat.number}.
                          </span>
                        )}
                      </div>
                    )}

                    <div
                      style={{
                        display: 'grid',
                        gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))',
                        gap: '1rem',
                      }}
                    >
                      <label>
                        Cédula *
                        <input
                          type="text"
                          inputMode="numeric"
                          required
                          minLength={10}
                          maxLength={10}
                          value={passenger.idNumber}
                          onChange={(event) =>
                            updatePassengerField(
                              seat.seatId,
                              'idNumber',
                              onlyDigits(event.target.value, 10),
                            )
                          }
                          style={{ display: 'block', width: '100%' }}
                        />
                      </label>

                      <label>
                        Nombres *
                        <input
                          type="text"
                          required
                          maxLength={100}
                          value={passenger.firstName}
                          onChange={(event) =>
                            updatePassengerField(
                              seat.seatId,
                              'firstName',
                              cleanName(event.target.value),
                            )
                          }
                          style={{ display: 'block', width: '100%' }}
                        />
                      </label>

                      <label>
                        Apellidos *
                        <input
                          type="text"
                          required
                          maxLength={100}
                          value={passenger.lastName}
                          onChange={(event) =>
                            updatePassengerField(
                              seat.seatId,
                              'lastName',
                              cleanName(event.target.value),
                            )
                          }
                          style={{ display: 'block', width: '100%' }}
                        />
                      </label>

                      <label>
                        Fecha de nacimiento
                        <input
                          type="date"
                          value={passenger.birthDate}
                          onChange={(event) =>
                            updatePassengerField(seat.seatId, 'birthDate', event.target.value)
                          }
                          style={{ display: 'block', width: '100%' }}
                        />
                      </label>

                      <label>
                        Teléfono
                        <input
                          type="tel"
                          maxLength={20}
                          value={passenger.phone}
                          onChange={(event) =>
                            updatePassengerField(
                              seat.seatId,
                              'phone',
                              cleanPhone(event.target.value),
                            )
                          }
                          style={{ display: 'block', width: '100%' }}
                        />
                      </label>

                      <label>
                        Correo electrónico
                        <input
                          type="email"
                          maxLength={150}
                          value={passenger.email}
                          onChange={(event) =>
                            updatePassengerField(seat.seatId, 'email', event.target.value)
                          }
                          style={{ display: 'block', width: '100%' }}
                        />
                      </label>

                      <label>
                        Categoría del pasajero *
                        <select
                          required
                          value={passenger.category}
                          onChange={(event) =>
                            updatePassengerField(
                              seat.seatId,
                              'category',
                              event.target.value as PassengerCategory,
                            )
                          }
                          style={{ display: 'block', width: '100%' }}
                        >
                          <option value="regular">Regular</option>
                          <option value="minor">Menor de edad</option>
                          <option value="senior">Tercera edad</option>
                          <option value="disability">Persona con discapacidad</option>
                        </select>
                      </label>
                    </div>
                  </fieldset>
                );
              })}

              {submitError && (
                <p
                  role="alert"
                  className="passenger-trip-search__error"
                  style={{ marginTop: '1rem' }}
                >
                  {submitError}
                </p>
              )}

              <fieldset className="passenger-trip-seats__payment-method">
                <legend>Elige cómo pagar la compra</legend>
                <label>
                  <input
                    type="radio"
                    name="purchase-payment-method"
                    value="deposit"
                    checked={paymentMethod === 'deposit'}
                    onChange={() => setPaymentMethod('deposit')}
                    disabled={submitting}
                  />
                  Depósito bancario
                </label>
                <label>
                  <input
                    type="radio"
                    name="purchase-payment-method"
                    value="transfer"
                    checked={paymentMethod === 'transfer'}
                    onChange={() => setPaymentMethod('transfer')}
                    disabled={submitting}
                  />
                  Transferencia bancaria
                </label>
                {paymentInfoError && (
                  <p role="alert" className="passenger-trip-search__error">
                    {paymentInfoError}
                  </p>
                )}
              </fieldset>

              {selectedTicketSummary.length > 0 && (
                <section
                  className="passenger-trip-seats__ticket-summary"
                  aria-labelledby="ticket-summary-title"
                >
                  <h3 id="ticket-summary-title">Resumen de boletos</h3>
                  <ul>
                    {selectedTicketSummary.map(({ seat, passenger, basePrice, estimatedPrice }) => (
                      <li key={seat.seatId}>
                        <div>
                          <strong>
                            Asiento {seat.number} · {seat.seatType === 'vip' ? 'VIP' : 'Normal'}
                          </strong>
                          <span>{formatPassengerCategory(passenger.category)}</span>
                        </div>
                        <div>
                          {passenger.category !== 'regular' && (
                            <small>{formatMoney(basePrice)} base</small>
                          )}
                          <strong>{formatMoney(estimatedPrice)}</strong>
                        </div>
                      </li>
                    ))}
                  </ul>
                  <div className="passenger-trip-seats__ticket-total">
                    <span>Monto total estimado</span>
                    <strong>{formatMoney(estimatedTotal)}</strong>
                  </div>
                  <p>
                    El total final puede variar por descuentos aplicados al pasajero y se confirma al
                    crear la reserva.
                  </p>
                </section>
              )}

              {/* Botones de acción: Reservar o Comprar */}
              <div style={{ display: 'flex', gap: '1rem', marginTop: '1.5rem', flexWrap: 'wrap' }}>
                <button
                  type="button"
                  className="passenger-trip-search__button passenger-trip-search__button--secondary"
                  disabled={submitting}
                  onClick={() => handleProcessReservation('reserve')}
                >
                  {submitting ? 'Procesando...' : 'Reservar'}
                </button>
                <button
                  type="button"
                  className="passenger-trip-search__button"
                  disabled={submitting || !paymentInfo}
                  onClick={() => handleProcessReservation('buy')}
                >
                  {submitting ? 'Procesando...' : 'Comprar'}
                </button>
              </div>

              <p style={{ marginTop: '0.75rem', fontSize: '0.85rem', color: '#6b7280' }}>
                <strong>Reservar:</strong> aparta los asientos temporalmente y paga después.
                <br />
                <strong>Comprar:</strong> aparta los asientos mientras realizas el pago y envías el
                comprobante para revisión.
              </p>
            </form>
          )}
        </div>
      )}
    </section>
  );
}
