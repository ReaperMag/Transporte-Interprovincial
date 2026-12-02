import { BrowserRouter, Routes } from 'react-router-dom';
import { adminRoutes } from './adminRoutes';
import { passengerRoutes } from './passengerRoutes';
import { publicRoutes } from './publicRoutes';
import { oficinistaRoutes } from './oficinistaRoutes';
import { cooperativeRoutes } from './cooperativeRoutes';
import { personalBusRoutes } from './personalBusRoutes';
import { SessionBackGuard } from '../../features/auth/components/SessionBackGuard';

export function AppRouter() {
  return (
    <BrowserRouter>
      <SessionBackGuard />
      <Routes>
        {publicRoutes}
        {adminRoutes}
        {passengerRoutes}
        {oficinistaRoutes}
        {cooperativeRoutes}
        {personalBusRoutes}
      </Routes>
    </BrowserRouter>
  );
}
