import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getPassengerProfile, type PassengerProfile } from '../services/passenger.service';
import { TripSearchPanel } from '../components/TripSearchPanel';
import './PassengerDashboardPage.css';

export function PassengerDashboardPage({ isPublic = false }: { isPublic?: boolean }) {
  const [profile, setProfile] = useState<PassengerProfile | null>(null);
  const [isLoadingProfile, setIsLoadingProfile] = useState(!isPublic);
  const [profileError, setProfileError] = useState<string | null>(null);

  // Cargar perfil del pasajero
  useEffect(() => {
    if (isPublic) return;
    let active = true;

    getPassengerProfile()
      .then((profileData) => {
        if (active) setProfile(profileData);
      })
      .catch((err) => {
        if (active) {
          setProfileError(err instanceof Error ? err.message : 'Error al cargar información.');
        }
      })
      .finally(() => {
        if (active) setIsLoadingProfile(false);
      });

    return () => {
      active = false;
    };
  }, [isPublic]);

  const fullName = profile ? [profile.firstName, profile.lastName].filter(Boolean).join(' ') : '';

  if (isLoadingProfile) {
    return <p role="status">Cargando panel del pasajero...</p>;
  }

  if (profileError) {
    return (
      <p role="alert" className="passenger-dashboard__error">
        {profileError}
      </p>
    );
  }

  return (
    <section className="passenger-dashboard" aria-label="Panel principal del pasajero">
      <header className="passenger-dashboard__header">
        <p className="passenger-dashboard__eyebrow">TRANSPORTE INTERPROVINCIAL</p>
        <h1>
          {isPublic
            ? 'Tu próximo viaje comienza aquí'
            : `¡Bienvenido${fullName ? `, ${fullName}` : ''}!`}
        </h1>
        <p>
          Consulta rutas, horarios y tarifas para los <strong>próximos 7 días</strong>.{' '}
          {isPublic
            ? 'Encuentra tu viaje e inicia sesión o crea una cuenta para reservar tu asiento.'
            : 'Adquiere tus boletos con selección de asiento en tiempo real.'}
        </p>
      </header>

      {/* Barra de accesos directos rápidos */}
      {!isPublic && (
        <div className="passenger-dashboard__quick-links">
          <Link to="/pasajero/reservas" className="passenger-dashboard__quick-link">
            <span>📋</span>
            <div>
              <strong>Mis Reservas</strong>
              <small>Revisar reservas y pagos pendientes</small>
            </div>
          </Link>
          <Link to="/pasajero/boletos" className="passenger-dashboard__quick-link">
            <span>🎟️</span>
            <div>
              <strong>Mis Boletos</strong>
              <small>Ver boletos emitidos y códigos QR</small>
            </div>
          </Link>
          <Link to="/pasajero/perfil" className="passenger-dashboard__quick-link">
            <span>👤</span>
            <div>
              <strong>Mi Perfil</strong>
              <small>Cédula, correo y categoría</small>
            </div>
          </Link>
        </div>
      )}

      {/* Sección principal de Rutas y Salidas */}
      <TripSearchPanel isPublic={isPublic} />
    </section>
  );
}
