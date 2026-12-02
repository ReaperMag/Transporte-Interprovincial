import { LoginForm } from '../components/LoginForm';
import type { LoginFormProps } from '../types/auth.types';
import './LoginPage.css';
import { AuthScene } from '../components/AuthScene';
import { BrandMark } from '../../../shared/components/BrandMark';

export function LoginPage(props: LoginFormProps) {
  return (
    <main className="login-page">
      <AuthScene />
      <section className="login-page__card" aria-labelledby="login-title">
        <BrandMark className="login-page__brand" />
        <header className="login-page__header">
          <h1 className="login-page__title" id="login-title">
            Iniciar sesión
          </h1>

          <p className="login-page__description">Compra tus boletos y viaja sin hacer fila.</p>
        </header>

        <LoginForm {...props} />
      </section>
    </main>
  );
}
