import type { ReservationSeatRead } from '../services/reservation.service';
import { getPassengerCategoryLabel } from '../utils/passengerCategory';
import './ReservationPriceBreakdown.css';

function formatMoney(value: number): string {
  return new Intl.NumberFormat('es-EC', {
    style: 'currency',
    currency: 'USD',
  }).format(value);
}

function formatSeatType(seatType: string): string {
  if (seatType === 'vip') return 'VIP';
  return seatType.charAt(0).toUpperCase() + seatType.slice(1);
}

/**
 * Porcentaje del descuento a partir de los valores que calcula la API (no aplica ninguna
 * regla propia). Sin tarifa base no se muestra, para no dividir entre cero.
 */
function getDiscountPercent(basePrice: number, discountAmount: number): number | null {
  if (basePrice <= 0) return null;
  return Math.round((discountAmount / basePrice) * 100);
}

interface ReservationPriceBreakdownProps {
  seats: ReservationSeatRead[];
  /** Total calculado por la API; no se recalcula en el frontend. */
  total: string | number;
  totalLabel?: string;
}

/**
 * Desglose del precio de una reserva: por asiento, la tarifa base, el descuento con su
 * categoría y el precio final; al final, el total y el ahorro si hay descuentos.
 */
export function ReservationPriceBreakdown({
  seats,
  total,
  totalLabel = 'Total',
}: ReservationPriceBreakdownProps) {
  const rows = seats.map((seat) => ({
    seat,
    basePrice: Number(seat.basePrice),
    discountAmount: Number(seat.discountAmount),
    price: Number(seat.price),
  }));
  const subtotal = rows.reduce((sum, row) => sum + row.basePrice, 0);
  const savings = rows.reduce((sum, row) => sum + row.discountAmount, 0);

  return (
    <div className="reservation-price-breakdown">
      <ul className="reservation-price-breakdown__seats">
        {rows.map(({ seat, basePrice, discountAmount, price }) => {
          const hasDiscount = discountAmount > 0;
          const percent = hasDiscount ? getDiscountPercent(basePrice, discountAmount) : null;

          return (
            <li key={seat.seatId} className="reservation-price-breakdown__seat">
              <div className="reservation-price-breakdown__seat-header">
                <div className="reservation-price-breakdown__seat-info">
                  <strong>
                    Asiento {seat.seatNumber} · {formatSeatType(seat.seatType)}
                  </strong>
                  <span>{seat.passengerName}</span>
                </div>
                <strong className="reservation-price-breakdown__price">{formatMoney(price)}</strong>
              </div>

              {hasDiscount && (
                <dl className="reservation-price-breakdown__details">
                  <div>
                    <dt>Tarifa</dt>
                    <dd>{formatMoney(basePrice)}</dd>
                  </div>
                  <div className="reservation-price-breakdown__discount">
                    <dt>
                      Descuento por {getPassengerCategoryLabel(seat.passengerCategory)}
                      {percent !== null && ` (${percent} %)`}
                    </dt>
                    <dd>−{formatMoney(discountAmount)}</dd>
                  </div>
                </dl>
              )}
            </li>
          );
        })}
      </ul>

      <dl className="reservation-price-breakdown__totals">
        {savings > 0 && (
          <>
            <div>
              <dt>Subtotal</dt>
              <dd>{formatMoney(subtotal)}</dd>
            </div>
            <div className="reservation-price-breakdown__discount">
              <dt>Ahorro por descuentos</dt>
              <dd>−{formatMoney(savings)}</dd>
            </div>
          </>
        )}
        <div className="reservation-price-breakdown__total">
          <dt>{totalLabel}</dt>
          <dd>{formatMoney(Number(total))}</dd>
        </div>
      </dl>
    </div>
  );
}
