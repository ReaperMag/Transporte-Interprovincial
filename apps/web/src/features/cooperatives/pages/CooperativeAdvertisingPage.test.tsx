import { act } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  getAdvertisingRate,
  getAdvertisingSlots,
  getEligibleAdvertisingRoutes,
  getRouteAdvertisements,
  type RouteAdvertisement,
} from '../services/advertising.service';
import { getAuthenticatedCooperativeProfile } from '../services/cooperative.service';
import { CooperativeAdvertisingPage } from './CooperativeAdvertisingPage';

vi.mock('../services/advertising.service', () => ({
  createRouteAdvertisement: vi.fn(),
  getAdvertisingRate: vi.fn(),
  getAdvertisingSlots: vi.fn(),
  getEligibleAdvertisingRoutes: vi.fn(),
  getRouteAdvertisements: vi.fn(),
  payForRouteAdvertisement: vi.fn(),
}));

vi.mock('../services/cooperative.service', () => ({
  getAuthenticatedCooperativeProfile: vi.fn(),
}));

function advertisement(
  id: number,
  originCity: string,
  destinationCity: string,
  status: RouteAdvertisement['status'],
  paymentStatus: RouteAdvertisement['payment']['status'],
): RouteAdvertisement {
  return {
    id,
    cooperativeId: 1,
    routeId: id,
    route: { id, originCity, destinationCity },
    durationDays: 7,
    dailyRate: '2.00',
    totalAmount: '14.00',
    createdAt: '2026-12-01T10:00:00Z',
    startsAt: null,
    expiresAt: null,
    status,
    payment: {
      id,
      amount: '14.00',
      method: 'card',
      transactionReference: null,
      status: paymentStatus,
      attemptedAt: '2026-12-01T10:00:00Z',
      approvedAt: null,
    },
    paymentHistory: [],
  };
}

describe('CooperativeAdvertisingPage route organization', () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    Object.defineProperty(globalThis, 'IS_REACT_ACT_ENVIRONMENT', {
      configurable: true,
      value: true,
    });
    container = document.createElement('div');
    document.body.append(container);
    root = createRoot(container);

    vi.mocked(getAdvertisingRate).mockResolvedValue({
      dailyRate: '2.00',
      currency: 'USD',
    });
    vi.mocked(getAdvertisingSlots).mockResolvedValue({
      assignedSlots: 8,
      occupiedSlots: 3,
      availableSlots: 5,
    });
    vi.mocked(getEligibleAdvertisingRoutes).mockResolvedValue([
      { id: 11, originCity: 'Quito', destinationCity: 'Loja', availableTrips: 4 },
      { id: 12, originCity: 'Cuenca', destinationCity: 'Quito', availableTrips: 2 },
    ]);
    vi.mocked(getRouteAdvertisements).mockResolvedValue([
      advertisement(21, 'Quito', 'Guayaquil', 'active', 'approved'),
      advertisement(22, 'Cuenca', 'Loja', 'expired', 'approved'),
      advertisement(23, 'Ambato', 'Quito', 'pending', 'pending'),
      advertisement(24, 'Ibarra', 'Quito', 'pending', 'rejected'),
    ]);
    vi.mocked(getAuthenticatedCooperativeProfile).mockResolvedValue({
      id: 1,
      name: 'Cooperativa de prueba',
      ruc: '0000000000001',
      address: null,
      phone: null,
      email: null,
      logoUrl: null,
      primaryColor: null,
      secondaryColor: null,
      facebookUrl: null,
      instagramUrl: null,
      tiktokUrl: null,
      websiteUrl: null,
      description: null,
      paymentReviewTimeoutMinutes: 30,
    });
  });

  afterEach(() => {
    act(() => root.unmount());
    container.remove();
    vi.clearAllMocks();
  });

  async function renderPage(): Promise<void> {
    await act(async () => {
      root.render(<CooperativeAdvertisingPage />);
      await Promise.resolve();
      await Promise.resolve();
    });
  }

  it('searches eligible routes by city and route number', async () => {
    await renderPage();

    const search = container.querySelector<HTMLInputElement>(
      '[aria-label="Buscar rutas elegibles"]',
    );
    expect(container.querySelectorAll('.cooperative-advertising__route-card')).toHaveLength(2);
    expect(search).not.toBeNull();

    await act(async () => {
      const setValue = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set;
      setValue?.call(search, '12');
      search?.dispatchEvent(new Event('input', { bubbles: true }));
    });

    expect(container.querySelectorAll('.cooperative-advertising__route-card')).toHaveLength(1);
    expect(container.textContent).toContain('Cuenca');
    expect(container.textContent).not.toContain('Quito → Loja');
  });

  it.each([
    ['4111111111111111', true],
    ['4222222222222', true],
    ['5555555555554444', true],
    ['4111111111111112', false],
    ['378282246310005', false],
    ['6011111111111117', false],
  ])('checks the card number %s in the payment form', async (cardNumber, isAccepted) => {
    await renderPage();

    const retry = [...container.querySelectorAll('button')].find(
      (button) => button.textContent === 'Completar pago',
    );
    await act(async () => {
      retry?.click();
    });

    const input = container.querySelector<HTMLInputElement>('input[inputmode="numeric"]');
    expect(input).not.toBeNull();

    await act(async () => {
      const setValue = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set;
      setValue?.call(input, cardNumber);
      input?.dispatchEvent(new Event('input', { bubbles: true }));
    });

    expect(container.textContent?.includes('Debe ser una Visa o Mastercard')).toBe(!isAccepted);
  });

  it('filters the advertisement history by status and text query', async () => {
    await renderPage();

    const pendingFilter = [...container.querySelectorAll('button')].find((button) =>
      button.textContent?.includes('Pendientes'),
    );
    expect(pendingFilter).toBeDefined();

    await act(async () => {
      pendingFilter?.click();
    });

    expect(container.querySelectorAll('.cooperative-advertising__advertisement')).toHaveLength(1);
    expect(container.textContent).toContain('Ambato → Quito');

    const search = container.querySelector<HTMLInputElement>(
      '[aria-label="Buscar en mis publicidades"]',
    );
    expect(search).not.toBeNull();

    await act(async () => {
      const setValue = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set;
      setValue?.call(search, 'Ibarra');
      search?.dispatchEvent(new Event('input', { bubbles: true }));
    });

    expect(container.querySelectorAll('.cooperative-advertising__advertisement')).toHaveLength(0);
    expect(container.textContent).toContain('No hay publicidades que coincidan');
  });
});
