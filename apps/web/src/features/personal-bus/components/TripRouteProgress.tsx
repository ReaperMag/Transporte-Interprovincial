import type { CSSProperties } from 'react';
import './TripRouteProgress.css';

interface RouteStop {
  cityId: number;
  cityName: string;
  arrivalAt: string | null;
}

interface TripRouteProgressProps {
  originCityName: string;
  destinationCityName: string;
  stops: RouteStop[];
}

type PointState = 'completed' | 'next' | 'pending';

interface RoutePoint {
  key: string;
  name: string;
  state: PointState;
  x: number;
}

const VIEW_WIDTH = 1000;
const ROAD_START = 70;
const ROAD_END = 930;
const ROAD_Y = 176;

/**
 * Recorrido del viaje en curso: el bus avanza por la carretera entre la
 * última parada registrada y la siguiente.
 */
export function TripRouteProgress({
  originCityName,
  destinationCityName,
  stops,
}: TripRouteProgressProps) {
  const nextStop = stops.findIndex((stop) => stop.arrivalAt === null);
  // Índice de la siguiente parada contando el origen como el punto 0.
  const nextIndex = nextStop >= 0 ? nextStop + 1 : stops.length + 1;
  const names = [originCityName, ...stops.map((stop) => stop.cityName), destinationCityName];
  const step = (ROAD_END - ROAD_START) / (names.length - 1);

  const points: RoutePoint[] = names.map((name, index) => ({
    key: `${index}-${name}`,
    name,
    state: index < nextIndex ? 'completed' : index === nextIndex ? 'next' : 'pending',
    x: ROAD_START + step * index,
  }));

  // El bus va a mitad de camino entre la parada anterior y la siguiente.
  const busX = ROAD_START + step * (nextIndex - 1) + step * 0.55;
  const nextName = names[nextIndex] ?? destinationCityName;
  const completedStops = Math.min(nextIndex - 1, stops.length);

  return (
    <section className="trip-route" aria-label="Progreso del recorrido">
      <header className="trip-route__heading">
        <div>
          <span className="trip-route__live" aria-hidden="true" />
          <strong>Recorrido en curso</strong>
          <small>En camino a {nextName}</small>
        </div>
        <span className="trip-route__count">
          {completedStops} de {stops.length} paradas
        </span>
      </header>

      <div className="trip-route__scene">
        <svg
          className="trip-route__svg"
          viewBox={`0 0 ${VIEW_WIDTH} 204`}
          role="img"
          aria-label={`Bus en camino a ${nextName}`}
        >
          <defs>
            <linearGradient id="trip-route-sky" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#bfe4f2" />
              <stop offset="100%" stopColor="#f4fbfb" />
            </linearGradient>
            <linearGradient id="trip-route-body" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#2f7fd1" />
              <stop offset="100%" stopColor="#1b4f97" />
            </linearGradient>
            <radialGradient id="trip-route-sun">
              <stop offset="0%" stopColor="#ffe08a" />
              <stop offset="100%" stopColor="#ffe08a" stopOpacity="0" />
            </radialGradient>
          </defs>

          <rect width={VIEW_WIDTH} height="204" fill="url(#trip-route-sky)" />
          <circle
            className="trip-route__sun-glow"
            cx="860"
            cy="52"
            r="46"
            fill="url(#trip-route-sun)"
          />
          <circle cx="860" cy="52" r="20" fill="#f6c446" />

          <g className="trip-route__clouds">
            <g className="trip-route__cloud trip-route__cloud--slow">
              <ellipse cx="160" cy="44" rx="36" ry="12" fill="#fff" />
              <ellipse cx="184" cy="36" rx="22" ry="12" fill="#fff" />
            </g>
            <g className="trip-route__cloud trip-route__cloud--fast">
              <ellipse cx="560" cy="30" rx="30" ry="10" fill="#fff" />
              <ellipse cx="580" cy="23" rx="18" ry="10" fill="#fff" />
            </g>
          </g>

          {/* Cordillera con nieve y lomas cercanas */}
          <path
            d="M0 132 L90 74 L150 112 L240 52 L330 118 L420 70 L520 124 L610 60 L700 116 L800 80 L900 118 L1000 88 L1000 160 L0 160 Z"
            fill="#9fbfc4"
          />
          <path
            d="M240 52 L262 66 L250 70 L232 64 Z M610 60 L634 75 L620 78 L600 71 Z M420 70 L440 82 L428 85 L410 79 Z"
            fill="#ffffff"
            opacity="0.9"
          />
          <path
            d="M0 150 C140 120 260 140 380 146 C520 152 640 118 780 132 C880 142 940 128 1000 124 L1000 190 L0 190 Z"
            fill="#a8d39a"
          />

          {/* Carretera */}
          <rect x="0" y={ROAD_Y - 24} width={VIEW_WIDTH} height="48" fill="#4a5a61" />
          <rect x="0" y={ROAD_Y - 24} width={VIEW_WIDTH} height="4" fill="#dfe7e9" />
          <rect x="0" y={ROAD_Y + 20} width={VIEW_WIDTH} height="4" fill="#dfe7e9" />
          <line
            className="trip-route__lane"
            x1="0"
            y1={ROAD_Y}
            x2={VIEW_WIDTH}
            y2={ROAD_Y}
            stroke="#f2d16b"
            strokeWidth="4"
            strokeDasharray="26 22"
          />
          <line
            className="trip-route__traveled"
            x1={ROAD_START}
            y1={ROAD_Y + 14}
            x2={busX}
            y2={ROAD_Y + 14}
            stroke="#f28c28"
            strokeWidth="5"
            strokeLinecap="round"
          />

          {/* Paradas */}
          {points.map((point) => (
            <g key={point.key} className={`trip-route__stop trip-route__stop--${point.state}`}>
              {point.state === 'next' && (
                <circle className="trip-route__pulse" cx={point.x} cy={ROAD_Y - 52} r="18" />
              )}
              <path
                d={`M${point.x} ${ROAD_Y - 26} C${point.x - 4} ${ROAD_Y - 38} ${point.x - 14} ${ROAD_Y - 44} ${point.x - 14} ${ROAD_Y - 54} A14 14 0 1 1 ${point.x + 14} ${ROAD_Y - 54} C${point.x + 14} ${ROAD_Y - 44} ${point.x + 4} ${ROAD_Y - 38} ${point.x} ${ROAD_Y - 26} Z`}
              />
              {point.state === 'completed' ? (
                <path
                  d={`M${point.x - 6} ${ROAD_Y - 54} l4 4 l8 -9`}
                  fill="none"
                  stroke="#fff"
                  strokeWidth="3"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              ) : (
                <circle cx={point.x} cy={ROAD_Y - 54} r="5" fill="#fff" />
              )}
            </g>
          ))}

          {/* Bus */}
          <g
            className="trip-route__bus-track"
            style={{ transform: `translateX(${busX - 70}px)` } as CSSProperties}
          >
            <g className="trip-route__smoke" aria-hidden="true">
              <circle cx="-6" cy={ROAD_Y - 6} r="6" />
              <circle cx="-6" cy={ROAD_Y - 6} r="6" />
              <circle cx="-6" cy={ROAD_Y - 6} r="6" />
            </g>
            <g className="trip-route__bus">
              <rect
                x="0"
                y={ROAD_Y - 62}
                width="140"
                height="52"
                rx="12"
                fill="url(#trip-route-body)"
              />
              <path d={`M0 ${ROAD_Y - 30} H140 V${ROAD_Y - 22} H0 Z`} fill="#f28c28" />
              <path
                d={`M118 ${ROAD_Y - 62} Q140 ${ROAD_Y - 62} 140 ${ROAD_Y - 40} V${ROAD_Y - 36} H118 Z`}
                fill="#bfe6f5"
              />
              {[8, 32, 56, 80].map((x) => (
                <rect key={x} x={x} y={ROAD_Y - 54} width="20" height="16" rx="3" fill="#d8f0fa" />
              ))}
              <rect x="102" y={ROAD_Y - 54} width="12" height="34" rx="2" fill="#d8f0fa" />
              <rect x="134" y={ROAD_Y - 22} width="6" height="5" rx="2" fill="#fff4b0" />
              <rect x="0" y={ROAD_Y - 22} width="5" height="5" rx="2" fill="#ff6b5b" />
              {[30, 112].map((x) => (
                <g key={x} transform={`translate(${x} ${ROAD_Y - 10})`}>
                  <g className="trip-route__wheel">
                    <circle r="11" fill="#1f2a30" />
                    <circle r="5" fill="#c9d3d6" />
                    <path d="M0 -9 V9 M-9 0 H9" stroke="#1f2a30" strokeWidth="2" />
                  </g>
                </g>
              ))}
            </g>
          </g>
        </svg>

        <ol className="trip-route__labels">
          {points.map((point) => (
            <li
              key={point.key}
              className={`trip-route__label trip-route__label--${point.state}`}
              style={{ left: `${(point.x / VIEW_WIDTH) * 100}%` }}
            >
              <strong>{point.name}</strong>
              <small>
                {point.state === 'completed'
                  ? 'Completada'
                  : point.state === 'next'
                    ? 'Siguiente'
                    : 'Pendiente'}
              </small>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
