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
import './CooperativeAdvertisingPage.css';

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

function isValidCardNumber(value: string): boolean {
  if (!/^[0-9]{16}$/.test(value)) return false;
  const firstTwo = Number(value.slice(0, 2));
  const firstFour = Number(value.slice(0, 4));
  if (!((firstTwo >= 51 && firstTwo <= 55) || (firstFour >= 2221 && firstFour <= 2720))) {
    return false;
  }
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

function statusLabel(status: RouteAdvertisement['status']): string {
  return { pending: 'Pendiente de pago', active: 'Activa', expired: 'Expirada' }[status];
}

function paymentLabel(status: RouteAdvertisement['payment']['status']): string {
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
  const [rate, setRate] = useState<AdvertisingRate | null>(null);
  const [slots, setSlots] = useState<AdvertisingSlots | null>(null);
  const [routes, setRoutes] = useState<EligibleAdvertisingRoute[]>([]);
  const [advertisements, setAdvertisements] = useState<RouteAdvertisement[]>([]);
  const [routeId, setRouteId] = useState('');
  const [durationDays, setDurationDays] = useState('7');
  const [paymentTarget, setPaymentTarget] = useState<RouteAdvertisement | null>(null);
  const [paymentForm, setPaymentForm] = useState<PaymentForm>(emptyPayment);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const total = useMemo(() => {
    const days = Number(durationDays);
    return rate && Number.isInteger(days) && days > 0
      ? (Number(rate.dailyRate) * days).toFixed(2)
      : '0.00';
  }, [durationDays, rate]);

  const refresh = useCallback(async () => {
    const [nextRate, nextSlots, nextRoutes, nextAdvertisements] = await loadAdvertisingData();
    setRate(nextRate);
    setSlots(nextSlots);
    setRoutes(nextRoutes);
    setAdvertisements(nextAdvertisements);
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
  }, [refresh]);

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setNotice(null);
    setSaving(true);
    try {
      const advertisement = await createRouteAdvertisement({
        routeId: Number(routeId),
        durationDays: Number(durationDays),
      });
      setPaymentTarget(advertisement);
      setPaymentForm(emptyPayment);
      setNotice('Contratación creada. Completa el pago ficticio para activar la publicidad.');
      await refresh();
    } catch (createError: unknown) {
      setError(createError instanceof Error ? createError.message : 'No se pudo crear la contratación.');
    } finally {
      setSaving(false);
    }
  }

  async function handlePayment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setNotice(null);
    if (!paymentTarget) return;
    setSaving(true);
    try {
      const updated = await payForRouteAdvertisement(paymentTarget.id, paymentForm);
      setPaymentTarget(null);
      setNotice(`Pago aprobado. La publicidad de ${updated.route.originCity} a ${updated.route.destinationCity} está activa.`);
      await refresh();
    } catch (paymentError: unknown) {
      const message = paymentError instanceof Error ? paymentError.message : 'No se pudo procesar el pago.';
      setError(message);
      await refresh();
    } finally {
      setPaymentForm(emptyPayment);
      setSaving(false);
    }
  }

  return (
    <section className="cooperative-advertising" aria-labelledby="cooperative-advertising-title">
      <header className="cooperative-advertising__heading">
        <div>
          <p className="cooperative-advertising__eyebrow">Promoción de rutas</p>
          <h1 id="cooperative-advertising-title">Publicidad patrocinada</h1>
          <p>Contrata visibilidad para una ruta y paga de forma ficticia dentro de la aplicación.</p>
        </div>
        {slots && (
          <div className="cooperative-advertising__slot-card" aria-label="Espacios publicitarios">
            <strong>{slots.availableSlots} disponibles</strong>
            <span>{slots.occupiedSlots} de {slots.maxSlots} espacios en uso</span>
          </div>
        )}
      </header>

      {error && <p className="cooperative-advertising__message cooperative-advertising__message--error" role="alert">{error}</p>}
      {notice && <p className="cooperative-advertising__message" role="status">{notice}</p>}
      {loading ? (
        <p className="cooperative-advertising__message" role="status">Cargando opciones de publicidad...</p>
      ) : (
        <div className="cooperative-advertising__grid">
          <section className="cooperative-advertising__panel" aria-labelledby="advertising-contract-title">
            <h2 id="advertising-contract-title">Nueva contratación</h2>
            {paymentTarget ? (
              <form className="cooperative-advertising__form" onSubmit={(event) => void handlePayment(event)}>
                <div className="cooperative-advertising__payment-summary">
                  <span>{paymentTarget.route.originCity} → {paymentTarget.route.destinationCity}</span>
                  <strong>{paymentTarget.durationDays} días · ${paymentTarget.totalAmount} USD</strong>
                </div>
                <p className="cooperative-advertising__warning">Simulación únicamente. No introduzcas datos de una tarjeta real.</p>
                <p className="cooperative-advertising__test-hint">Datos ficticios de prueba: Mastercard 5555555555554444 · código 123.</p>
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
                  Número Mastercard ficticio
                  <input
                    autoComplete="off"
                    inputMode="numeric"
                    onChange={(event) => setPaymentForm({ ...paymentForm, cardNumber: event.target.value })}
                    value={paymentForm.cardNumber}
                  />
                  {paymentForm.cardNumber && !isValidCardNumber(paymentForm.cardNumber) && (
                    <small className="cooperative-advertising__field-hint">Debe ser una Mastercard ficticia de 16 dígitos con checksum válido.</small>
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
                      <small className="cooperative-advertising__field-hint">Selecciona un mes de vencimiento vigente.</small>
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
                      <small className="cooperative-advertising__field-hint">Usa un código ficticio de tres dígitos.</small>
                    )}
                  </label>
                </div>
                <div className="cooperative-advertising__actions">
                  <button disabled={saving} type="submit">{saving ? 'Procesando...' : 'Pagar y activar'}</button>
                  <button className="cooperative-advertising__button-secondary" onClick={() => setPaymentTarget(null)} type="button">Cancelar</button>
                </div>
              </form>
            ) : slots?.availableSlots === 0 ? (
              <p className="cooperative-advertising__empty">Alcanzaste el límite global de espacios para tu cooperativa.</p>
            ) : routes.length === 0 ? (
              <p className="cooperative-advertising__empty">No hay rutas activas elegibles con viajes disponibles.</p>
            ) : (
              <form className="cooperative-advertising__form" onSubmit={(event) => void handleCreate(event)}>
                <label>
                  Ruta elegible
                  <select onChange={(event) => setRouteId(event.target.value)} required value={routeId}>
                    <option value="">Selecciona una ruta</option>
                    {routes.map((route) => (
                      <option key={route.id} value={route.id}>
                        {route.originCity} → {route.destinationCity} · {route.availableTrips} viajes disponibles
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Días contratados
                  <input
                    min={1}
                    onChange={(event) => setDurationDays(event.target.value)}
                    required
                    type="number"
                    value={durationDays}
                  />
                </label>
                <div className="cooperative-advertising__price">
                  <span>Tarifa diaria</span><strong>${rate?.dailyRate ?? '2.00'} USD</strong>
                  <span>Importe estimado</span><strong>${total} USD</strong>
                </div>
                <p className="cooperative-advertising__hint">El importe final se calcula y verifica en el servidor.</p>
                <button disabled={saving || !routeId} type="submit">{saving ? 'Creando...' : 'Continuar al pago'}</button>
              </form>
            )}
          </section>

          <section className="cooperative-advertising__panel cooperative-advertising__history" aria-labelledby="advertising-history-title">
            <div className="cooperative-advertising__section-heading">
              <div><h2 id="advertising-history-title">Tus contrataciones</h2><p>Historial de pagos y vigencia</p></div>
            </div>
            {advertisements.length === 0 ? (
              <p className="cooperative-advertising__empty">Todavía no tienes contrataciones publicitarias.</p>
            ) : (
              <div className="cooperative-advertising__history-list">
                {advertisements.map((advertisement) => (
                  <article className="cooperative-advertising__advertisement" key={advertisement.id}>
                    <div className="cooperative-advertising__advertisement-heading">
                      <div><strong>{advertisement.route.originCity} → {advertisement.route.destinationCity}</strong><span>{advertisement.durationDays} días · ${advertisement.totalAmount} USD</span></div>
                      <span className={`cooperative-advertising__badge cooperative-advertising__badge--${advertisement.status}`}>{statusLabel(advertisement.status)}</span>
                    </div>
                    <dl>
                      <div><dt>Pago</dt><dd>{paymentLabel(advertisement.payment.status)}</dd></div>
                      <div><dt>Contratada</dt><dd>{formatDate(advertisement.createdAt)}</dd></div>
                      <div><dt>Vence</dt><dd>{formatDate(advertisement.expiresAt)}</dd></div>
                    </dl>
                    {advertisement.status === 'pending' && (
                      <button
                        className="cooperative-advertising__retry"
                        onClick={() => { setPaymentTarget(advertisement); setPaymentForm(emptyPayment); }}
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
      )}
    </section>
  );
}
