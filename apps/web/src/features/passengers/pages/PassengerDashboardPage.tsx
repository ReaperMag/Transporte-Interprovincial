import { useEffect, useState } from 'react';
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
        <p className="passenger-dashboard__eyebrow">RUTAECUADOR</p>
        <h1>
          {isPublic
            ? 'Tu próximo viaje comienza aquí'
            : `¡Bienvenido${fullName ? `, ${fullName}` : ''}!`}
        </h1>
        <p>
          Consulta rutas, horarios y tarifas en la <strong>fecha que elijas</strong>.{' '}
          {isPublic
            ? 'Encuentra tu viaje e inicia sesión o crea una cuenta para reservar tu asiento.'
            : 'Adquiere tus boletos con selección de asiento en tiempo real.'}
        </p>
      </header>

      {/* Sección principal de Rutas y Salidas */}
      <TripSearchPanel isPublic={isPublic} />
    </section>
  );
}
