import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../../auth/context/useAuth';

interface ReserveTripLinkProps {
  seatSelectionPath: string;
  className?: string;
  children?: ReactNode;
}

/**
 * Enlace para reservar un viaje. Un pasajero con sesión va directo a la selección de
 * asientos; sin sesión, se pide iniciar sesión y, al hacerlo, el inicio de sesión
 * devuelve al usuario a ese mismo viaje.
 */
export function ReserveTripLink({
  seatSelectionPath,
  className = 'passenger-trip-row__button passenger-trip-row__button--reserve',
  children = 'Reservar',
}: ReserveTripLinkProps) {
  const { account } = useAuth();
  const hasPassengerSession = account?.accountType === 'passenger';

  return (
    <Link
      to={hasPassengerSession ? seatSelectionPath : '/login'}
      state={hasPassengerSession ? undefined : { returnTo: seatSelectionPath }}
      className={className}
    >
      {children}
    </Link>
  );
}
