export type AdvertisementStatus = 'pending' | 'active' | 'expired';
export type AdvertisingPaymentStatus = 'pending' | 'approved' | 'rejected';

export interface AdminAdvertisingPayment {
  id: number;
  amount: string;
  method: 'card' | 'cash' | 'deposit' | 'transfer';
  transactionReference: string | null;
  status: AdvertisingPaymentStatus;
  attemptedAt: string;
  approvedAt: string | null;
}

export interface AdminAdvertisingItem {
  id: number;
  cooperativeId: number;
  cooperativeName: string;
  routeId: number;
  route: { id: number; originCity: string; destinationCity: string };
  durationDays: number;
  dailyRate: string;
  totalAmount: string;
  createdAt: string;
  startsAt: string | null;
  expiresAt: string | null;
  status: AdvertisementStatus;
  payment: AdminAdvertisingPayment;
  paymentHistory: AdminAdvertisingPayment[];
}

export interface AdminAdvertisingOverview {
  items: AdminAdvertisingItem[];
  summary: {
    activeAdvertisements: number;
    expiredAdvertisements: number;
    approvedPayments: number;
    rejectedPayments: number;
  };
  assignments: AdminAdvertisingAssignment[];
  cooperatives: Array<{ id: number; name: string }>;
}

export interface AdminAdvertisingAssignment {
  id: number | null;
  cooperativeId: number;
  cooperativeName: string;
  assignedSlots: number;
  occupiedSlots: number;
  availableSlots: number;
  createdAt: string | null;
  updatedAt: string | null;
  updatedByEmail: string | null;
}

export interface AdvertisingFilters {
  cooperativeId: string;
  routeId: string;
  status: string;
  dateFrom: string;
  dateTo: string;
}

export class AdvertisingAdminError extends Error {
  constructor(message: string, public readonly status: number) {
    super(message);
    this.name = 'AdvertisingAdminError';
  }
}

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
    throw new AdvertisingAdminError('No se pudo conectar con el servidor.', 0);
  }

  if (!response.ok) {
    let message = 'No fue posible consultar la administración de publicidad.';
    try {
      const body: unknown = await response.json();
      if (typeof body === 'object' && body !== null && 'detail' in body && typeof body.detail === 'string') {
        message = body.detail;
      }
    } catch {
      throw new AdvertisingAdminError(message, response.status);
    }
    throw new AdvertisingAdminError(message, response.status);
  }

  return (await response.json()) as T;
}

export function getAdminAdvertising(
  filters: AdvertisingFilters,
  signal?: AbortSignal,
): Promise<AdminAdvertisingOverview> {
  const params = new URLSearchParams();
  if (filters.cooperativeId) params.set('cooperative_id', filters.cooperativeId);
  if (filters.routeId) params.set('route_id', filters.routeId);
  if (filters.status) params.set('status', filters.status);
  if (filters.dateFrom) params.set('date_from', filters.dateFrom);
  if (filters.dateTo) params.set('date_to', filters.dateTo);
  const query = params.size ? `?${params.toString()}` : '';
  return request(`/api/v1/admin/advertising${query}`, { signal });
}

export function updateAdminAdvertisingAssignment(
  cooperativeId: number,
  assignedSlots: number,
): Promise<AdminAdvertisingOverview> {
  return request(`/api/v1/admin/advertising/assignments/${cooperativeId}`, {
    method: 'PUT',
    body: JSON.stringify({ assignedSlots }),
  });
}
