export interface AdvertisingRate {
  dailyRate: string;
  currency: string;
}

export interface AdvertisingSlots {
  assignedSlots: number;
  occupiedSlots: number;
  availableSlots: number;
}

export interface EligibleAdvertisingRoute {
  id: number;
  originCity: string;
  destinationCity: string;
  availableTrips: number;
}

export interface AdvertisingPayment {
  id: number;
  amount: string;
  method: 'card' | 'cash' | 'deposit' | 'transfer';
  transactionReference: string | null;
  status: 'pending' | 'approved' | 'rejected';
  attemptedAt: string;
  approvedAt: string | null;
}

export interface RouteAdvertisement {
  id: number;
  cooperativeId: number;
  routeId: number;
  route: {
    id: number;
    originCity: string;
    destinationCity: string;
  };
  durationDays: number;
  dailyRate: string;
  totalAmount: string;
  createdAt: string;
  startsAt: string | null;
  expiresAt: string | null;
  status: 'pending' | 'active' | 'expired';
  payment: AdvertisingPayment;
  paymentHistory: AdvertisingPayment[];
}

const advertisingUrl = '/api/v1/cooperatives/me/advertising';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, {
      ...init,
      credentials: 'same-origin',
      headers: {
        ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
        ...init?.headers,
      },
    });
  } catch {
    throw new Error('No se pudo conectar con el servidor.');
  }

  if (!response.ok) {
    let message = 'No fue posible completar la operación de publicidad.';
    try {
      const body: unknown = await response.json();
      if (typeof body === 'object' && body !== null && 'detail' in body) {
        const detail = body.detail;
        if (typeof detail === 'string') message = detail;
      }
    } catch {
      throw new Error(message);
    }
    throw new Error(message);
  }

  return (await response.json()) as T;
}

export function getAdvertisingRate(): Promise<AdvertisingRate> {
  return request('/api/v1/advertising/daily-rate');
}

export function getAdvertisingSlots(): Promise<AdvertisingSlots> {
  return request(`${advertisingUrl}/slots`);
}

export function getEligibleAdvertisingRoutes(): Promise<EligibleAdvertisingRoute[]> {
  return request(`${advertisingUrl}/eligible-routes`);
}

export function getRouteAdvertisements(): Promise<RouteAdvertisement[]> {
  return request(advertisingUrl);
}

export function createRouteAdvertisement(input: {
  routeId: number;
  durationDays: number;
}): Promise<RouteAdvertisement> {
  return request(advertisingUrl, {
    method: 'POST',
    body: JSON.stringify({ ...input, paymentMethod: 'card' }),
  });
}

export function payForRouteAdvertisement(
  advertisementId: number,
  input: { cardNumber: string; expiryDate: string; securityCode: string },
): Promise<RouteAdvertisement> {
  return request(`${advertisingUrl}/${advertisementId}/simulate-payment`, {
    method: 'POST',
    body: JSON.stringify(input),
  });
}
