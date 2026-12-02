import 'leaflet/dist/leaflet.css';
import { CircleMarker, MapContainer, Polyline, TileLayer, Tooltip } from 'react-leaflet';
import type { RoutePathSegment } from '../services/trip.service';
import type { MappablePoint } from './tripFormat';

const ROUTE_COLOR = '#0e5a6b';
const MUTED_COLOR = '#9aa5ab';

/** Mapa con el recorrido del viaje: trazo por carretera entre sus puntos. */
export default function TripRouteMap({
  points,
  segments,
}: {
  points: MappablePoint[];
  segments: RoutePathSegment[];
}) {
  const positions = [
    ...points.map((point) => [point.latitude, point.longitude] as [number, number]),
    ...segments.flatMap((segment) => segment.path),
  ];

  return (
    <MapContainer
      className="passenger-trip-map"
      bounds={positions}
      boundsOptions={{ padding: [32, 32] }}
      scrollWheelZoom={false}
      aria-label="Mapa del recorrido del viaje"
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      {segments.map((segment) => (
        <Polyline
          key={`${segment.fromCityId}-${segment.toCityId}`}
          positions={segment.path}
          pathOptions={{
            color: segment.inSegment ? ROUTE_COLOR : MUTED_COLOR,
            weight: 4,
            dashArray: segment.inSegment ? undefined : '6 8',
          }}
        >
          {segment.distanceKm !== null && segment.distanceKm !== undefined && (
            <Tooltip permanent={false} sticky>
              {Number(segment.distanceKm).toLocaleString('es-EC', {
                maximumFractionDigits: 2,
              })}{' '}
              km
            </Tooltip>
          )}
        </Polyline>
      ))}
      {points.map((point) => (
        <CircleMarker
          key={point.cityId}
          center={[point.latitude, point.longitude]}
          radius={point.kind === 'stop' ? 6 : 9}
          pathOptions={{
            color: '#ffffff',
            weight: 2,
            fillOpacity: 1,
            fillColor: !point.inSegment
              ? MUTED_COLOR
              : point.kind === 'origin'
                ? '#2e8b57'
                : point.kind === 'destination'
                  ? '#c0392b'
                  : ROUTE_COLOR,
          }}
        >
          <Tooltip permanent direction="top" offset={[0, -8]}>
            {point.name}
          </Tooltip>
        </CircleMarker>
      ))}
    </MapContainer>
  );
}
