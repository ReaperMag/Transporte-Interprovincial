import './BrandMark.css';

interface BrandMarkProps {
  className?: string;
}

/** Logo y nombre de RutaEcuador para los encabezados y las pantallas de acceso. */
export function BrandMark({ className }: BrandMarkProps) {
  return (
    <span className={`brand-mark${className ? ` ${className}` : ''}`}>
      <span className="brand-mark__logo">
        <img src={`${import.meta.env.BASE_URL}images/brand/logo-rutaecuador.png`} alt="" />
      </span>
      <span className="brand-mark__name">
        RutaEcuador
        <small>Tránsito interprovincial</small>
      </span>
    </span>
  );
}
