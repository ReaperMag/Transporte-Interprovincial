import { useState } from 'react';
import { Outlet, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../../features/auth/context/useAuth';
import {
  InstitutionalSidebar,
  type SidebarSection,
} from '../../features/cooperatives/components/InstitutionalSidebar';
import './PassengerLayout.css';

const sections: readonly SidebarSection[] = [
  { to: '/pasajero', label: 'Buscar viajes', icon: 'route', end: true },
  { to: '/pasajero/reservas', label: 'Mis reservas', icon: 'receipt' },
  { to: '/pasajero/boletos', label: 'Mis boletos', icon: 'ticket', end: true },
  { to: '/pasajero/perfil', label: 'Mi perfil', icon: 'profile', end: true },
];

// Nombre de la página actual para la miga de pan de la barra superior.
function currentPageTitle(pathname: string): string {
  if (pathname.startsWith('/pasajero/reservas/')) return 'Pago de la reserva';
  if (pathname.startsWith('/pasajero/reservas')) return 'Mis reservas';
  if (pathname.startsWith('/pasajero/boletos')) return 'Mis boletos';
  if (pathname.startsWith('/pasajero/perfil')) return 'Mi perfil';
  if (pathname.endsWith('/asientos')) return 'Selección de asientos';
  return 'Buscar viajes';
}

export function PassengerLayout() {
  const { account, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [error, setError] = useState<string | null>(null);

  async function handleLogout() {
    setError(null);

    try {
      await logout();
      navigate('/', { replace: true });
    } catch {
      setError('No se pudo cerrar la sesión. Inténtalo nuevamente.');
    }
  }

  return (
    <div className="passenger-layout">
      <InstitutionalSidebar
        cooperativeName="TRANSPORTE"
        brandLabel="Transporte Interprovincial"
        panelLabel="Panel del pasajero"
        navigationLabel="Navegación del pasajero"
        sections={sections}
        accountEmail={account?.email}
        accountRole="Pasajero"
        fallbackInitials="PA"
      />

      <div className="passenger-layout__main">
        <header className="passenger-layout__header">
          <div className="passenger-layout__breadcrumb">
            <span>Mis viajes</span>
            <b aria-hidden="true">/</b>
            <strong>{currentPageTitle(location.pathname)}</strong>
          </div>

          <div className="passenger-layout__account">
            {account?.email && <span>{account.email}</span>}
            <button type="button" onClick={() => void handleLogout()}>
              Cerrar sesión
            </button>
          </div>
        </header>

        {error && (
          <p className="passenger-layout__error" role="alert">
            {error}
          </p>
        )}

        <main className="passenger-layout__content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
