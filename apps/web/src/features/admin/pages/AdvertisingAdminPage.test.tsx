import { act } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  getAdminAdvertising,
  type AdminAdvertisingOverview,
} from '../services/advertising.service';
import { AdvertisingAdminPage } from './AdvertisingAdminPage';

vi.mock('../services/advertising.service', () => ({
  getAdminAdvertising: vi.fn(),
  updateAdminAdvertisingAssignment: vi.fn(),
}));

describe('AdvertisingAdminPage', () => {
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
  });

  afterEach(() => {
    act(() => root.unmount());
    container.remove();
    vi.clearAllMocks();
  });

  it('keeps the admin page visible and reports missing assignment data from an older API', async () => {
    vi.mocked(getAdminAdvertising).mockResolvedValue({
      items: [],
      summary: {
        activeAdvertisements: 0,
        expiredAdvertisements: 0,
        approvedPayments: 0,
        rejectedPayments: 0,
      },
      cooperatives: [],
    } as unknown as AdminAdvertisingOverview);

    await act(async () => {
      root.render(<AdvertisingAdminPage />);
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(container.textContent).toContain('Publicidad y pagos');
    expect(container.textContent).toContain('La API no devolvió las asignaciones publicitarias');
    expect(container.textContent).toContain('Historial de contrataciones');
  });
});
