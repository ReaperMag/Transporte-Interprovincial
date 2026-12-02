import { PASSWORD_REQUIREMENTS } from '../utils/validation';
import './PasswordChecklist.css';

interface PasswordChecklistProps {
  id?: string;
  password: string;
  className?: string;
}

/** Lista de requisitos de la contraseña que se van marcando mientras se escribe. */
export function PasswordChecklist({ id, password, className }: PasswordChecklistProps) {
  return (
    <ul
      id={id}
      className={`password-checklist${className ? ` ${className}` : ''}`}
      aria-label="Requisitos de la contraseña"
    >
      {PASSWORD_REQUIREMENTS.map((requirement) => {
        const met = requirement.isMet(password);
        return (
          <li
            key={requirement.label}
            className={`password-checklist__item${met ? ' password-checklist__item--met' : ''}`}
          >
            <span className="password-checklist__icon" aria-hidden="true">
              {met ? '✓' : ''}
            </span>
            {requirement.label}
            <span className="password-checklist__hidden">
              {met ? ' (cumplido)' : ' (pendiente)'}
            </span>
          </li>
        );
      })}
    </ul>
  );
}
