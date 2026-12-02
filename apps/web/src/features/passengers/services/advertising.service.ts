export interface ActiveSponsoredRoute {
  id: number;
  cooperativeId: number;
  cooperativeName: string;
  cooperativeLogoUrl: string | null;
  routeId: number;
  route: {
    id: number;
    originCity: string;
    destinationCity: string;
  };
  startsAt: string;
  expiresAt: string;
}

export interface SponsoredRoutesResponse {
  items: ActiveSponsoredRoute[];
  rotationIntervalSeconds: number;
}

export async function getActiveSponsoredRoutes(): Promise<SponsoredRoutesResponse> {
  let response: Response;
  try {
    response = await fetch('/api/v1/advertising/active', {
      credentials: 'same-origin',
    });
  } catch {
    throw new Error('No se pudo conectar para consultar las rutas destacadas.');
  }

  if (!response.ok) {
    throw new Error('No se pudieron cargar las rutas destacadas.');
  }

  const items = (await response.json()) as ActiveSponsoredRoute[];
  const rotationIntervalSeconds = Number(response.headers.get('X-Advertising-Rotation-Seconds'));

  return {
    items,
    rotationIntervalSeconds:
      Number.isSafeInteger(rotationIntervalSeconds) && rotationIntervalSeconds > 0
        ? rotationIntervalSeconds
        : 30,
  };
}
