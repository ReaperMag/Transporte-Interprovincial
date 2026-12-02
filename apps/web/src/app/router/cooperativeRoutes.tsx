import { Navigate, Route } from 'react-router-dom';
import { RequireCooperative } from '../../features/auth/components/RequireCooperative';
import { CooperativeDashboardPage } from '../../features/cooperatives/pages/CooperativeDashboardPage';
import { CooperativeBusGroupsPage } from '../../features/cooperatives/pages/CooperativeBusGroupsPage';
import { CooperativeSeatTypesPage } from '../../features/cooperatives/pages/CooperativeSeatTypesPage';
import { CooperativeConfigurationPage } from '../../features/cooperatives/pages/CooperativeConfigurationPage';
import { CooperativeLayout } from '../../features/cooperatives/components/CooperativeLayout';
import { CooperativeBusesPage } from '../../features/cooperatives/pages/CooperativeBusesPage';
import {
  CooperativeFrequenciesPage,
  CooperativeRoutesPage,
} from '../../features/cooperatives/pages/CooperativeRoutesPage';
import { CooperativeOfficeUsersPage } from '../../features/cooperatives/pages/CooperativeOfficeUsersPage';
import { CooperativeBusStaffPage } from '../../features/cooperatives/pages/CooperativeBusStaffPage';
import { CooperativeBusHistoryPage } from '../../features/reports/pages/CooperativeBusHistoryPage';
import { CooperativeTripReportPage } from '../../features/reports/pages/TripReportPage';
import { CooperativeAdvertisingPage } from '../../features/cooperatives/pages/CooperativeAdvertisingPage';

export const cooperativeRoutes = (
  <Route
    path="/cooperativa"
    element={
      <RequireCooperative>
        <CooperativeLayout />
      </RequireCooperative>
    }
  >
    <Route index element={<Navigate to="panel" replace />} />
    <Route path="panel" element={<CooperativeDashboardPage />} />
    <Route path="configuracion" element={<CooperativeConfigurationPage />} />
    <Route path="grupos" element={<CooperativeBusGroupsPage />} />
    <Route path="rutas" element={<CooperativeRoutesPage />} />
    <Route path="frecuencias" element={<CooperativeFrequenciesPage />} />
    <Route path="buses" element={<CooperativeBusesPage />} />
    <Route path="tipos-asiento" element={<CooperativeSeatTypesPage />} />
    <Route path="oficinistas" element={<CooperativeOfficeUsersPage />} />
    <Route path="personal-bus" element={<CooperativeBusStaffPage />} />
    <Route path="reportes" element={<CooperativeBusHistoryPage />} />
    <Route path="publicidad" element={<CooperativeAdvertisingPage />} />
    <Route path="reportes/viajes/:tripId" element={<CooperativeTripReportPage />} />
  </Route>
);
