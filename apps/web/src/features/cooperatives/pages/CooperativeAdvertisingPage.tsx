import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react';
import {
  createRouteAdvertisement,
  getAdvertisingRate,
  getAdvertisingSlots,
  getEligibleAdvertisingRoutes,
  getRouteAdvertisements,
  payForRouteAdvertisement,
  type AdvertisingRate,
  type AdvertisingSlots,
  type EligibleAdvertisingRoute,
  type RouteAdvertisement,
} from '../services/advertising.service';
import { getAuthenticatedCooperativeProfile } from '../services/cooperative.service';
import './CooperativeAdvertisingPage.css';

type ContractStep = 'routes' | 'duration' | 'confirmation' | 'payment';
type HistoryFilter = 'all' | 'active' | 'pending' | 'expired' | 'rejected';

type PaymentForm = {
  cardNumber: string;
  expiryDate: string;
  securityCode: string;
};

const emptyPayment: PaymentForm = {
  cardNumber: '',
  expiryDate: '',
  securityCode: '',
};

function isVisaNumber(value: string): boolean {
  return /^4([0-9]{12}|[0-9]{15}|[0-9]{18})$/.test(value);
}

function isMastercardNumber(value: string): boolean {
  if (!/^[0-9]{16}$/.test(value)) return false;
  const firstTwo = Number(value.slice(0, 2));
  const firstFour = Number(value.slice(0, 4));
  return (firstTwo >= 51 && firstTwo <= 55) || (firstFour >= 2221 && firstFour <= 2720);
}

function isValidCardNumber(value: string): boolean {
  if (!isVisaNumber(value) && !isMastercardNumber(value)) return false;
  const checksum = [...value]
    .reverse()
    .map(Number)
    .reduce((sum, digit, index) => {
      if (index % 2 === 1) {
        digit *= 2;
        if (digit > 9) digit -= 9;
      }
      return sum + digit;
    }, 0);
  return checksum % 10 === 0;
}

function isValidExpiry(value: string): boolean {
  if (!/^[0-9]{4}-(0[1-9]|1[0-2])$/.test(value)) return false;
  const [year, month] = value.split('-').map(Number);
  const today = new Date();
  return year > today.getFullYear() ||
    (year === today.getFullYear() && month >= today.getMonth() + 1);
}

function getTestExpiryMonth(): string {
  const future = new Date();
  future.setFullYear(future.getFullYear() + 2);
  return `${future.getFullYear()}-${String(future.getMonth() + 1).padStart(2, '0')}`;
}

function formatDate(value: string | null): string {
  return value
    ? new Intl.DateTimeFormat('es-EC', { dateStyle: 'medium' }).format(new Date(value))
    : 'Pendiente';
}

function advertisementStatusLabel(status: RouteAdvertisement['status']): string {
  return { pending: 'Pendiente', active: 'Activa', expired: 'Expirada' }[status];
}

function paymentStatusLabel(status: RouteAdvertisement['payment']['status']): string {
  return { pending: 'Pendiente', approved: 'Aprobado', rejected: 'Rechazado' }[status];
}

function loadAdvertisingData() {
  return Promise.all([
    getAdvertisingRate(),
    getAdvertisingSlots(),
    getEligibleAdvertisingRoutes(),
    getRouteAdvertisements(),
  ]);
}

export function CooperativeAdvertisingPage() {
  const [cooperativeName, setCooperativeName] = useState('Tu cooperativa');
  const [rate, setRate] = useState<AdvertisingRate | null>(null);
  const [slots, setSlots] = useState<AdvertisingSlots | null>(null);
  const [routes, setRoutes] = useState<EligibleAdvertisingRoute[]>([]);
  const [advertisements, setAdvertisements] = useState<RouteAdvertisement[]>([]);
  const [selectedRoute, setSelectedRoute] = useState<EligibleAdvertisingRoute | null>(null);
  const [durationDays, setDurationDays] = useState('7');
  const [step, setStep] = useState<ContractStep>('routes');
  const [historyFilter, setHistoryFilter] = useState<HistoryFilter>('all');
  const [routeSearch, setRouteSearch] = useState('');
  const [advertisementSearch, setAdvertisementSearch] = useState('');
  const [paymentTarget, setPaymentTarget] = useState<RouteAdvertisement | null>(null);
  const [paymentForm, setPaymentForm] = useState<PaymentForm>(emptyPayment);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const total = useMemo(() => {
    const days = Number(durationDays);
    return rate && Number.isSafeInteger(days) && days > 0
      ? (Number(rate.dailyRate) * days).toFixed(2)
      : '0.00';
  }, [durationDays, rate]);

  const visibleRoutes = useMemo(() => {
    const query = routeSearch.trim().toLocaleLowerCase('es');
    return routes.filter((route) =>
      `${route.id} ${route.originCity} ${route.destinationCity}`
        .toLocaleLowerCase('es')
        .includes(query),
    );
  }, [routeSearch, routes]);

  const advertisementCounts = useMemo<Record<HistoryFilter, number>>(
    () => ({
      all: advertisements.length,
      active: advertisements.filter((item) => item.status === 'active').length,
      pending: advertisements.filter(
        (item) => item.status === 'pending' && item.payment.status === 'pending',
      ).length,
      expired: advertisements.filter((item) => item.status === 'expired').length,
      rejected: advertisements.filter((item) => item.payment.status === 'rejected').length,
    }),
    [advertisements],
  );

  const visibleAdvertisements = useMemo(() => {
    const query = advertisementSearch.trim().toLocaleLowerCase('es');
    return advertisements.filter((item) => {
      const matchesFilter =
        historyFilter === 'all' ||
        (historyFilter === 'active' && item.status === 'active') ||
        (historyFilter === 'pending' &&
          item.status === 'pending' &&
          item.payment.status === 'pending') ||
        (historyFilter === 'expired' && item.status === 'expired') ||
        (historyFilter === 'rejected' && item.payment.status === 'rejected');
      const matchesSearch =
        `${item.id} ${item.routeId} ${item.route.originCity} ${item.route.destinationCity}`
          .toLocaleLowerCase('es')
          .includes(query);
      return matchesFilter && matchesSearch;
    });
  }, [advertisements, advertisementSearch, historyFilter]);

  const refresh = useCallback(async () => {
    const [nextRate, nextSlots, nextRoutes, nextAdvertisements] = await loadAdvertisingData();
    setRate(nextRate);
    setSlots(nextSlots);
    setRoutes(nextRoutes);
    setAdvertisements(nextAdvertisements);
    return nextAdvertisements;
  }, []);

  useEffect(() => {
    loadAdvertisingData()
      .then(([nextRate, nextSlots, nextRoutes, nextAdvertisements]) => {
        setRate(nextRate);
        setSlots(nextSlots);
        setRoutes(nextRoutes);
        setAdvertisements(nextAdvertisements);
      })
      .catch((loadError: unknown) => {
        setError(loadError instanceof Error ? loadError.message : 'No se pudo cargar publicidad.');
      })
      .finally(() => setLoading(false));

    getAuthenticatedCooperativeProfile()
      .then((profile) => setCooperativeName(profile.name))
      .catch((profileError: unknown) => {
        setError(profileError instanceof Error
          ? profileError.message
          : 'No se pudo cargar la información de la cooperativa.');
      });
  }, []);

  function chooseRoute(route: EligibleAdvertisingRoute) {
    setError(null);
    setNotice(null);
    setSelectedRoute(route);
    setDurationDays('7');
    setStep('duration');
  }

  function continueToConfirmation(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const days = Number(durationDays);
    if (!Number.isSafeInteger(days) || days <= 0) {
      setError('La duración debe ser un número entero de días mayor que cero.');
      return;
    }
    setError(null);
    setStep('confirmation');
  }

  async function confirmContract() {
    if (!selectedRoute) return;
    setError(null);
    setNotice(null);
    setSaving(true);
    try {
      const advertisement = await createRouteAdvertisement({
        routeId: selectedRoute.id,
        durationDays: Number(durationDays),
      });
      setPaymentTarget(advertisement);
      setPaymentForm(emptyPayment);
      setStep('payment');
      setNotice('Contratación creada. Completa el pago ficticio para activar la publicidad.');
      await refresh();
    } catch (createError: unknown) {
      setError(createError instanceof Error
        ? createError.message
        : 'No se pudo crear la contratación. Actualiza las rutas e inténtalo nuevamente.');
      try {
        await refresh();
      } catch {
        setError('No se pudo completar la contratación ni actualizar las rutas. Inténtalo nuevamente.');
      }
    } finally {
      setSaving(false);
    }
  }

  async function handlePayment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!paymentTarget) return;
    setError(null);
    setNotice(null);
    setSaving(true);
    try {
      const updated = await payForRouteAdvertisement(paymentTarget.id, paymentForm);
      setPaymentTarget(null);
      setStep('routes');
      setSelectedRoute(null);
      setNotice(
        `Pago aprobado. Vigencia del ${formatDate(updated.startsAt)} al ${formatDate(updated.expiresAt)}.`,
      );
      try {
        await refresh();
      } catch {
        setError('El pago fue aprobado, pero no se pudo actualizar la vista. Recarga para ver la vigencia.');
      }
    } catch (paymentError: unknown) {
      const message = paymentError instanceof Error
        ? paymentError.message
        : 'El pago no fue aprobado. Revisa los datos ficticios e inténtalo nuevamente.';
      setError(message);
      try {
        const latestAdvertisements = await refresh();
        const updated = latestAdvertisements.find((item) => item.id === paymentTarget.id);
        if (updated) setPaymentTarget(updated);
      } catch {
        setError(`${message} No se pudo actualizar el historial; vuelve a cargar la página.`);
      }
    } finally {
      setPaymentForm(emptyPayment);
      setSaving(false);
    }
  }

  function cancelPayment() {
    setPaymentTarget(null);
    setPaymentForm(emptyPayment);
    setSelectedRoute(null);
    setStep('routes');
    setError(null);
  }

  function retryPayment(advertisement: RouteAdvertisement) {
    setError(null);
    setNotice(null);
    setPaymentTarget(advertisement);
    setPaymentForm(emptyPayment);
    setSelectedRoute(null);
    setStep('payment');
  }

  return (
    <section className="cooperative-advertising" aria-labelledby="cooperative-advertising-title">
      <header className="cooperative-advertising__heading">
        <div>
          <p className="cooperative-advertising__eyebrow">Promoción de rutas</p>
          <h1 id="cooperative-advertising-title">Publicidad de mis rutas</h1>
          <p>Selecciona una ruta, define su duración y completa el pago ficticio desde la aplicación.</p>
        </div>
        {slots && (
          <div className="cooperative-advertising__slot-card" aria-label="Espacios publicitarios">
            <strong>{slots.availableSlots} disponibles</strong>
            <span>{slots.occupiedSlots} ocupados de {slots.assignedSlots} asignados</span>
          </div>
        )}
      </header>

      {error && (
        <p className="cooperative-advertising__message cooperative-advertising__message--error" role="alert">
          {error}
        </p>
      )}
      {notice && <p className="cooperative-advertising__message" role="status">{notice}</p>}

      {loading ? (
        <p className="cooperative-advertising__message" role="status">Cargando tus rutas y publicidades...</p>
      ) : (
        <>
          {step !== 'routes' && (
            <nav className="cooperative-advertising__steps" aria-label="Pasos de contratación">
              <span className={step === 'duration' ? 'is-current' : 'is-complete'}>1. Duración</span>
              <span className={step === 'confirmation' ? 'is-current' : ['payment'].includes(step) ? 'is-complete' : ''}>2. Confirmación</span>
              <span className={step === 'payment' ? 'is-current' : ''}>3. Pago</span>
            </nav>
          )}

          <div className="cooperative-advertising__grid">
            <section className="cooperative-advertising__panel" aria-labelledby="advertising-contract-title">
              <div className="cooperative-advertising__section-heading">
                <div>
                  <p className="cooperative-advertising__eyebrow">Contratación individual</p>
                  <h2 id="advertising-contract-title">
                    {step === 'routes' ? 'Elige una ruta elegible'
                      : step === 'duration' ? 'Paso 1 · Define la duración'
                        : step === 'confirmation' ? 'Paso 2 · Confirma la contratación'
                          : 'Paso 3 · Pago simulado'}
                  </h2>
                </div>
                {step !== 'routes' && step !== 'payment' && (
                  <button
                    className="cooperative-advertising__text-button"
                    onClick={() => setStep(step === 'confirmation' ? 'duration' : 'routes')}
                    type="button"
                  >
                    {step === 'confirmation' ? 'Volver' : 'Cancelar'}
                  </button>
                )}
              </div>

              {step === 'routes' && (
                slots?.availableSlots === 0 ? (
                  <p className="cooperative-advertising__empty">
                    {slots.assignedSlots === 0
                      ? 'Tu cooperativa no tiene espacios asignados. Contacta al administrador para solicitar una asignación.'
                      : 'No tienes espacios disponibles. Cuando venza una publicidad activa, podrás contratar otra ruta.'}
                  </p>
                ) : routes.length === 0 ? (
                  <p className="cooperative-advertising__empty">
                    No hay rutas activas elegibles con viajes disponibles en este momento.
                  </p>
                ) : (
                  <>
                    <div className="cooperative-advertising__route-tools">
                      <label className="cooperative-advertising__search">
                        Buscar ruta elegible
                        <input
                          aria-label="Buscar rutas elegibles"
                          onChange={(event) => setRouteSearch(event.target.value)}
                          placeholder="Origen, destino o número de ruta"
                          type="search"
                          value={routeSearch}
                        />
                      </label>
                      <span className="cooperative-advertising__result-count" role="status">
                        {visibleRoutes.length} de {routes.length} rutas
                      </span>
                    </div>
                    {visibleRoutes.length === 0 ? (
                      <p className="cooperative-advertising__empty">
                        No hay rutas que coincidan con tu búsqueda.
                      </p>
                    ) : (
                      <div className="cooperative-advertising__route-grid">
                        {visibleRoutes.map((route) => (
                          <article className="cooperative-advertising__route-card" key={route.id}>
                            <div className="cooperative-advertising__route-icon" aria-hidden="true">↗</div>
                            <span className="cooperative-advertising__route-availability">
                              <span aria-hidden="true" /> Disponible
                            </span>
                            <p className="cooperative-advertising__route-label">Ruta #{route.id}</p>
                            <h3>{route.originCity}<span aria-hidden="true"> → </span>{route.destinationCity}</h3>
                            <p className="cooperative-advertising__route-detail">
                              {route.availableTrips} {route.availableTrips === 1 ? 'viaje disponible' : 'viajes disponibles'}
                            </p>
                            <button
                              disabled={saving}
                              onClick={() => chooseRoute(route)}
                              type="button"
                            >
                              Contratar publicidad
                            </button>
                          </article>
                        ))}
                      </div>
                    )}
                  </>
                )
              )}

              {step === 'duration' && selectedRoute && (
                <form className="cooperative-advertising__form" onSubmit={continueToConfirmation}>
                  <div className="cooperative-advertising__selected-route">
                    <span>Ruta seleccionada</span>
                    <strong>{selectedRoute.originCity} → {selectedRoute.destinationCity}</strong>
                    <small>{selectedRoute.availableTrips} viajes disponibles</small>
                  </div>
                  <label>
                    Días de publicidad
                    <input
                      autoFocus
                      min={1}
                      onChange={(event) => setDurationDays(event.target.value)}
                      required
                      step={1}
                      type="number"
                      value={durationDays}
                    />
                  </label>
                  <div className="cooperative-advertising__price">
                    <span>Precio por día</span><strong>${rate?.dailyRate ?? '2.00'} USD</strong>
                    <span>Importe estimado</span><strong>${total} USD</strong>
                  </div>
                  <p className="cooperative-advertising__hint">
                    El importe definitivo se calcula y verifica en el servidor.
                  </p>
                  <button type="submit">Revisar contratación</button>
                </form>
              )}

              {step === 'confirmation' && selectedRoute && (
                <div className="cooperative-advertising__confirmation">
                  <p>Verifica los datos antes de crear la contratación y continuar al pago.</p>
                  <dl>
                    <div><dt>Cooperativa</dt><dd>{cooperativeName}</dd></div>
                    <div><dt>Ruta</dt><dd>{selectedRoute.originCity} → {selectedRoute.destinationCity}</dd></div>
                    <div><dt>Duración</dt><dd>{durationDays} días</dd></div>
                    <div><dt>Precio por día</dt><dd>${rate?.dailyRate ?? '2.00'} USD</dd></div>
                    <div className="cooperative-advertising__confirmation-total">
                      <dt>Total</dt><dd>${total} USD</dd>
                    </div>
                  </dl>
                  <p className="cooperative-advertising__hint">
                    Cada ruta tiene una contratación independiente. El precio y la duración no se modifican después de pagar.
                  </p>
                  <div className="cooperative-advertising__actions">
                    <button disabled={saving} onClick={() => void confirmContract()} type="button">
                      {saving ? 'Creando contratación...' : 'Confirmar y continuar al pago'}
                    </button>
                    <button
                      className="cooperative-advertising__button-secondary"
                      disabled={saving}
                      onClick={() => setStep('duration')}
                      type="button"
                    >
                      Cambiar duración
                    </button>
                  </div>
                </div>
              )}

              {step === 'payment' && paymentTarget && (
                <form className="cooperative-advertising__form" onSubmit={(event) => void handlePayment(event)}>
                  <div className="cooperative-advertising__payment-summary">
                    <span>{paymentTarget.route.originCity} → {paymentTarget.route.destinationCity}</span>
                    <strong>{paymentTarget.durationDays} días · ${paymentTarget.totalAmount} USD</strong>
                  </div>
                  {paymentTarget.payment.status === 'rejected' && (
                    <p className="cooperative-advertising__rejected-note">
                      El pago anterior fue rechazado. La publicidad sigue pendiente; puedes volver a intentar con datos de prueba válidos.
                    </p>
                  )}
                  <p className="cooperative-advertising__warning">
                    Simulación únicamente. No introduzcas datos de una tarjeta real.
                  </p>
                  <p className="cooperative-advertising__test-hint">
                    Datos ficticios: Visa 4111111111111111 o Mastercard 5555555555554444 · código 123.
                  </p>
                  <button
                    className="cooperative-advertising__test-fill"
                    onClick={() => setPaymentForm({
                      cardNumber: '5555555555554444',
                      expiryDate: getTestExpiryMonth(),
                      securityCode: '123',
                    })}
                    type="button"
                  >
                    Usar datos ficticios de prueba
                  </button>
                  <label>
                    Número de tarjeta ficticia (Visa o Mastercard)
                    <input
                      autoComplete="off"
                      inputMode="numeric"
                      onChange={(event) => setPaymentForm({ ...paymentForm, cardNumber: event.target.value })}
                      value={paymentForm.cardNumber}
                    />
                    {paymentForm.cardNumber && !isValidCardNumber(paymentForm.cardNumber) && (
                      <small className="cooperative-advertising__field-hint">
                        Debe ser una Visa o Mastercard ficticia con un número válido.
                      </small>
                    )}
                  </label>
                  <div className="cooperative-advertising__form-row">
                    <label>
                      Vencimiento
                      <input
                        autoComplete="off"
                        max="2099-12"
                        min="2020-01"
                        onChange={(event) => setPaymentForm({ ...paymentForm, expiryDate: event.target.value })}
                        type="month"
                        value={paymentForm.expiryDate}
                      />
                      {paymentForm.expiryDate && !isValidExpiry(paymentForm.expiryDate) && (
                        <small className="cooperative-advertising__field-hint">
                          Selecciona un mes de vencimiento futuro.
                        </small>
                      )}
                    </label>
                    <label>
                      Código de seguridad ficticio
                      <input
                        autoComplete="off"
                        inputMode="numeric"
                        onChange={(event) => setPaymentForm({ ...paymentForm, securityCode: event.target.value })}
                        type="password"
                        value={paymentForm.securityCode}
                      />
                      {paymentForm.securityCode && !/^[0-9]{3}$/.test(paymentForm.securityCode) && (
                        <small className="cooperative-advertising__field-hint">
                          Usa un código ficticio de tres dígitos.
                        </small>
                      )}
                    </label>
                  </div>
                  <div className="cooperative-advertising__actions">
                    <button disabled={saving} type="submit">
                      {saving ? 'Procesando...' : 'Pagar y activar'}
                    </button>
                    <button
                      className="cooperative-advertising__button-secondary"
                      disabled={saving}
                      onClick={cancelPayment}
                      type="button"
                    >
                      Pagar más tarde
                    </button>
                  </div>
                </form>
              )}
            </section>

            <section
              className="cooperative-advertising__panel cooperative-advertising__history"
              aria-labelledby="advertising-history-title"
            >
              <div className="cooperative-advertising__section-heading">
                <div>
                  <p className="cooperative-advertising__eyebrow">Solo visible para tu cooperativa</p>
                  <h2 id="advertising-history-title">Mis publicidades</h2>
                  <p>Consulta estados, pagos y fechas de vigencia.</p>
                </div>
              </div>
              <div className="cooperative-advertising__history-filters" aria-label="Filtrar publicidades">
                {([
                  ['all', 'Todas'],
                  ['active', 'Activas'],
                  ['pending', 'Pendientes'],
                  ['expired', 'Expiradas'],
                  ['rejected', 'Pagos rechazados'],
                ] as const).map(([value, label]) => (
                  <button
                    aria-pressed={historyFilter === value}
                    className={historyFilter === value ? 'is-selected' : ''}
                    key={value}
                    onClick={() => setHistoryFilter(value)}
                    type="button"
                  >
                    {label}
                    <span className="cooperative-advertising__filter-count" aria-hidden="true">
                      {advertisementCounts[value]}
                    </span>
                  </button>
                ))}
              </div>
              <label className="cooperative-advertising__search cooperative-advertising__history-search">
                Buscar en mis publicidades
                <input
                  aria-label="Buscar en mis publicidades"
                  onChange={(event) => setAdvertisementSearch(event.target.value)}
                  placeholder="Origen, destino o número de ruta"
                  type="search"
                  value={advertisementSearch}
                />
              </label>
              <p className="cooperative-advertising__result-count" role="status">
                Mostrando {visibleAdvertisements.length} de {advertisements.length} publicidades
              </p>
              {visibleAdvertisements.length === 0 ? (
                <p className="cooperative-advertising__empty">
                  {advertisements.length === 0
                    ? 'Aún no tienes contrataciones publicitarias.'
                    : 'No hay publicidades que coincidan con la búsqueda y el filtro.'}
                </p>
              ) : (
                <div className="cooperative-advertising__history-list">
                  {visibleAdvertisements.map((advertisement) => (
                    <article className="cooperative-advertising__advertisement" key={advertisement.id}>
                      <div className="cooperative-advertising__advertisement-heading">
                        <div>
                          <strong>{advertisement.route.originCity} → {advertisement.route.destinationCity}</strong>
                          <span>{advertisement.durationDays} días · ${advertisement.totalAmount} USD</span>
                        </div>
                        <span className={`cooperative-advertising__badge cooperative-advertising__badge--${advertisement.status}`}>
                          {advertisementStatusLabel(advertisement.status)}
                        </span>
                      </div>
                      <div className="cooperative-advertising__status-row">
                        <span className={`cooperative-advertising__badge cooperative-advertising__badge--payment-${advertisement.payment.status}`}>
                          Pago {paymentStatusLabel(advertisement.payment.status)}
                        </span>
                        {advertisement.payment.status === 'rejected' && (
                          <span className="cooperative-advertising__rejected-label">No se debitó ningún pago real</span>
                        )}
                      </div>
                      <dl>
                        <div><dt>Contratada</dt><dd>{formatDate(advertisement.createdAt)}</dd></div>
                        <div><dt>Inicio</dt><dd>{formatDate(advertisement.startsAt)}</dd></div>
                        <div><dt>Expiración</dt><dd>{formatDate(advertisement.expiresAt)}</dd></div>
                      </dl>
                      {advertisement.paymentHistory.length > 0 && (
                        <details className="cooperative-advertising__payment-history">
                          <summary>Historial de pagos ({advertisement.paymentHistory.length})</summary>
                          <ul>
                            {advertisement.paymentHistory.map((payment) => (
                              <li key={payment.id}>
                                <span>{paymentStatusLabel(payment.status)}</span>
                                <span>${payment.amount} USD</span>
                                <time dateTime={payment.attemptedAt}>{formatDate(payment.attemptedAt)}</time>
                              </li>
                            ))}
                          </ul>
                        </details>
                      )}
                      {advertisement.status === 'pending' && (
                        <button
                          className="cooperative-advertising__retry"
                          disabled={saving}
                          onClick={() => retryPayment(advertisement)}
                          type="button"
                        >
                          {advertisement.payment.status === 'rejected' ? 'Reintentar pago' : 'Completar pago'}
                        </button>
                      )}
                    </article>
                  ))}
                </div>
              )}
            </section>
          </div>
        </>
      )}
    </section>
  );
}
