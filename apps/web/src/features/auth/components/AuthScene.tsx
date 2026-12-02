import './AuthScene.css';

/** Fondo ilustrado de las pantallas de la cuenta: un bus y la cordillera detrás de la loma. */
export function AuthScene() {
  return (
    <div className="auth-scene" aria-hidden="true">
      <svg className="auth-scene__sky" viewBox="0 0 1440 400" preserveAspectRatio="xMidYMin slice">
        <circle className="auth-scene__sun" cx="1230" cy="96" r="44" />
        <g className="auth-scene__cloud auth-scene__cloud--slow">
          <ellipse cx="180" cy="90" rx="64" ry="20" />
          <ellipse cx="216" cy="74" rx="38" ry="22" />
        </g>
        <g className="auth-scene__cloud auth-scene__cloud--fast">
          <ellipse cx="980" cy="60" rx="52" ry="16" />
          <ellipse cx="1010" cy="48" rx="30" ry="18" />
        </g>
        <path
          className="auth-scene__route"
          d="M120 300 C260 150 420 230 520 140 M920 140 C1040 230 1140 120 1320 200"
        />
        {[
          [120, 300, 'auth-scene__pin--a'],
          [520, 140, 'auth-scene__pin--b'],
          [920, 140, 'auth-scene__pin--c'],
          [1320, 200, 'auth-scene__pin--d'],
        ].map(([x, y, extra]) => (
          <g key={extra} className={`auth-scene__pin ${extra}`}>
            <path
              d={`M${x} ${y} c-4 -12 -18 -18 -18 -32 a18 18 0 1 1 36 0 c0 14 -14 20 -18 32 z`}
            />
            <circle cx={x} cy={Number(y) - 32} r="7" />
          </g>
        ))}
      </svg>

      <svg
        className="auth-scene__ground"
        viewBox="0 0 1440 420"
        preserveAspectRatio="xMidYMax slice"
      >
        {/* Chimborazo detrás de la loma */}
        <path className="auth-scene__peak" d="M1010 330 L1220 70 L1440 300 L1440 360 L1010 360 Z" />
        <path
          className="auth-scene__snow"
          d="M1220 70 L1282 146 L1258 138 L1240 156 L1222 136 L1200 152 L1184 116 Z"
        />

        {/* Maleta */}
        <g className="auth-scene__suitcase">
          <rect x="1056" y="196" width="96" height="120" rx="14" />
          <rect x="1086" y="176" width="36" height="24" rx="8" fill="none" strokeWidth="8" />
          <path d="M1082 210 V300 M1126 210 V300" />
        </g>

        {/* Parada de bus */}
        <g className="auth-scene__stop">
          <rect x="414" y="150" width="8" height="170" rx="4" />
          <circle cx="418" cy="140" r="34" />
          <text x="418" y="148" textAnchor="middle">
            BUS
          </text>
        </g>

        <path className="auth-scene__hill" d="M0 290 Q720 130 1440 290 V420 H0 Z" />
        {/* Bus sobre la loma, inclinado según la pendiente */}
        <g transform="rotate(-9 212 250) translate(0 -60)">
          <g className="auth-scene__bus">
            <rect x="60" y="150" width="300" height="130" rx="26" fill="#0e5a6b" />
            <path d="M60 236 H360 V256 H60 Z" fill="#f0c27d" />
            <path d="M300 150 Q360 150 360 206 V222 H300 Z" fill="#cdeaf6" />
            {[76, 132, 188, 244].map((x) => (
              <rect key={x} x={x} y="170" width="44" height="42" rx="8" fill="#e3f4fb" />
            ))}
            <rect x="348" y="262" width="12" height="10" rx="4" fill="#fff4b0" />
            <text x="96" y="252" className="auth-scene__bus-name">
              RutaEcuador
            </text>
            {[124, 300].map((x) => (
              <g key={x} transform={`translate(${x} 284)`}>
                <g className="auth-scene__wheel">
                  <circle r="26" fill="#0f1c26" />
                  <circle r="11" fill="#c9d3d6" />
                  <path d="M0 -20 V20 M-20 0 H20" stroke="#0f1c26" strokeWidth="4" />
                </g>
              </g>
            ))}
          </g>
        </g>
      </svg>
    </div>
  );
}
