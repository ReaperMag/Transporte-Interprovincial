import 'leaflet/dist/leaflet.css';
import { CircleMarker, MapContainer, Polyline, TileLayer, Tooltip } from 'react-leaflet';
import type { MappablePoint } from './tripFormat';

const ROUTE_COLOR = '#0e5a6b';
const MUTED_COLOR = '#9aa5ab';

/** Mapa con el recorrido del viaje unido en línea recta entre sus puntos. */
export default function TripRouteMap({ points }: { points: MappablePoint[] }) {
  const positions = points.map((point) => [point.latitude, point.longitude] as [number, number]);
  const segments = points.slice(1).map((point, index) => ({
    key: `${points[index].cityId}-${point.cityId}`,
    positions: [positions[index], positions[index + 1]],
    active: points[index].inSegment && point.inSegment,
  }));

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
          key={segment.key}
          positions={segment.positions}
          pathOptions={{
            color: segment.active ? ROUTE_COLOR : MUTED_COLOR,
            weight: 4,
            dashArray: segment.active ? undefined : '6 8',
          }}
        />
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
