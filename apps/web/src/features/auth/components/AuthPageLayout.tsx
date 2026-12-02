import type { ReactNode } from 'react';

import '../pages/LoginPage.css';
import './LoginForm.css';
import './AccountRecovery.css';
import { AuthScene } from './AuthScene';
import { BrandMark } from '../../../shared/components/BrandMark';

interface AuthPageLayoutProps {
  titleId: string;
  title: string;
  description: string;
  kicker: string;
  children: ReactNode;
}

/** Mismo diseño de la pantalla de inicio de sesión para las pantallas de la cuenta. */
export function AuthPageLayout(props: AuthPageLayoutProps) {
  return (
    <main className="login-page">
      <AuthScene />
      <section className="login-page__card" aria-labelledby={props.titleId}>
        <BrandMark className="login-page__brand" />
        <header className="login-page__header">
          <p className="login-page__kicker">{props.kicker}</p>
          <h1 className="login-page__title" id={props.titleId}>
            {props.title}
          </h1>
          <p className="login-page__description">{props.description}</p>
        </header>

        {props.children}
      </section>
    </main>
  );
}
