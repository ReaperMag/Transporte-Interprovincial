import { useEffect, useRef } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';

import { useAuth } from '../context/useAuth';

function protectedPrefix(accountType: string): string | null {
  if (accountType === 'super_admin') return '/admin';
  if (accountType === 'cooperative') return '/cooperativa';
  if (accountType === 'oficinista') return '/oficinista';
  if (accountType === 'personal_bus') return '/personal-bus';
  if (accountType === 'passenger') return '/pasajero';
  return null;
}

export function SessionBackGuard() {
  const { account } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const protectedUrlRef = useRef<string | null>(null);

  useEffect(() => {
    if (!account) {
      protectedUrlRef.current = null;
      return;
    }

    const prefix = protectedPrefix(account.accountType);
    if (prefix && location.pathname === prefix) {
      protectedUrlRef.current = `${location.pathname}${location.search}${location.hash}`;
      window.history.pushState({ sessionGuard: true }, '', window.location.href);
      return;
    }
    if (prefix && location.pathname.startsWith(`${prefix}/`)) {
      protectedUrlRef.current = `${location.pathname}${location.search}${location.hash}`;
      window.history.pushState({ sessionGuard: true }, '', window.location.href);
    }
  }, [account, location.pathname, location.search, location.hash]);

  useEffect(() => {
    if (!account) return;

    const handlePopState = () => {
      const target = protectedUrlRef.current;
      if (target) {
        navigate(target, { replace: true });
      }
    };

    window.addEventListener('popstate', handlePopState);
    return () => window.removeEventListener('popstate', handlePopState);
  }, [account, navigate]);

  return null;
}
