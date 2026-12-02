import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import type { ReservationSeatRead } from '../services/reservation.service';
import { ReservationPriceBreakdown } from './ReservationPriceBreakdown';

function seat(overrides: Partial<ReservationSeatRead>): ReservationSeatRead {
  return {
    seatId: 1,
    seatNumber: 5,
    seatType: 'normal',
    passengerId: 1,
    passengerIdNumber: '1710034065',
    passengerName: 'Paula Pasajera',
    passengerCategory: 'regular',
    basePrice: '5.00',
    discountAmount: '0.00',
    price: '5.00',
    ...overrides,
  } as ReservationSeatRead;
}

function renderText(seats: ReservationSeatRead[], total: string, totalLabel?: string): string {
  const html = renderToStaticMarkup(
    <ReservationPriceBreakdown seats={seats} total={total} totalLabel={totalLabel} />,
  );
  const container = document.createElement('div');
  container.innerHTML = html;
  return (container.textContent ?? '').replace(/\s+/g, ' ');
}

describe('ReservationPriceBreakdown', () => {
  const regular = seat({});
  const senior = seat({
    seatId: 2,
    seatNumber: 6,
    passengerName: 'Rosa Mendoza',
    passengerCategory: 'senior',
    discountAmount: '2.50',
    price: '2.50',
  });

  it('muestra la tarifa, el descuento con su categoría y el ahorro de la API', () => {
    const text = renderText([regular, senior], '7.50');

    expect(text).toContain('Asiento 6 · Normal');
    expect(text).toContain('Rosa Mendoza');
    expect(text).toContain('Descuento por tercera edad (50 %)');
    expect(text).toContain('−$2,50');
    expect(text).toContain('Subtotal$10,00');
    expect(text).toContain('Ahorro por descuentos−$2,50');
    expect(text).toContain('Total$7,50');
  });

  it('muestra solo el precio y el total cuando no hay descuentos', () => {
    const text = renderText([regular], '5.00', 'Total a pagar');

    expect(text).toContain('Asiento 5 · Normal');
    expect(text).not.toContain('Descuento');
    expect(text).not.toContain('Subtotal');
    expect(text).toContain('Total a pagar$5,00');
  });

  it('no muestra porcentaje si la tarifa base es cero', () => {
    const free = seat({
      passengerCategory: 'minor',
      basePrice: '0',
      discountAmount: '1',
      price: '0',
    });

    const text = renderText([free], '0');

    expect(text).toContain('Descuento por menor de edad');
    expect(text).not.toContain('%');
  });
});
