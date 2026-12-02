import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react';

import {
  getCurrentAccount,
  logoutPassenger,
  refreshAuthenticatedSession,
  type AuthenticatedAccount,
} from '../services/login.service';
import { AuthContext } from './auth-context';

const SESSION_ACCOUNT_KEY = 'rutaecuador.auth.account';
const SESSION_DURATION_MS = 8 * 60 * 60 * 1000;

interface CachedSession {
  account: AuthenticatedAccount;
  expiresAt: number;
}

function readCachedAccount(): AuthenticatedAccount | null {
  try {
    const value = window.localStorage.getItem(SESSION_ACCOUNT_KEY);
    if (!value) return null;

    const cached = JSON.parse(value) as Partial<CachedSession>;
    if ('account' in cached && cached.account && typeof cached.expiresAt === 'number') {
      if (cached.expiresAt > Date.now()) return cached.account;
    } else if ('accountId' in cached) {
      const account = cached as unknown as AuthenticatedAccount;
      cacheAccount(account);
      return account;
    }

    cacheAccount(null);
  } catch {
    return null;
  }
  return null;
}

function cacheAccount(account: AuthenticatedAccount | null): void {
  try {
    if (account) {
      const cached: CachedSession = {
        account,
        expiresAt: Date.now() + SESSION_DURATION_MS,
      };
      window.localStorage.setItem(SESSION_ACCOUNT_KEY, JSON.stringify(cached));
    } else {
      window.localStorage.removeItem(SESSION_ACCOUNT_KEY);
    }
  } catch {
    // La caché es opcional; la cookie sigue siendo la fuente de verdad.
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const cachedAccount = readCachedAccount();
  const [account, setAccount] = useState<AuthenticatedAccount | null>(cachedAccount);
  const [isCheckingSession, setIsCheckingSession] = useState(cachedAccount === null);
  const accountRef = useRef<AuthenticatedAccount | null>(cachedAccount);
  const isRefreshingRef = useRef(false);
  const lastRefreshRef = useRef(0);

  const refreshSession = useCallback(async (knownAccount?: AuthenticatedAccount) => {
    if (knownAccount) {
      accountRef.current = knownAccount;
      setAccount(knownAccount);
      cacheAccount(knownAccount);
    }

    const now = Date.now();
    if (isRefreshingRef.current || now - lastRefreshRef.current < 1_000) {
      return accountRef.current;
    }

    isRefreshingRef.current = true;
    lastRefreshRef.current = now;

    try {
      const currentAccount = await refreshAuthenticatedSession();
      if (currentAccount !== null) {
        accountRef.current = currentAccount;
        setAccount(currentAccount);
        cacheAccount(currentAccount);
      } else {
        await new Promise((resolve) => window.setTimeout(resolve, 300));
        try {
          const confirmedAccount = await getCurrentAccount();
          if (confirmedAccount !== null) {
            accountRef.current = confirmedAccount;
            setAccount(confirmedAccount);
            cacheAccount(confirmedAccount);
            return confirmedAccount;
          }
        } catch {
          return accountRef.current;
        }

        if (!accountRef.current) {
          setAccount(null);
          cacheAccount(null);
        }
      }
      return accountRef.current;
    } catch {
      // Un error momentáneo de red o del servidor no debe cerrar una
      // sesión que ya estaba autenticada.
      return accountRef.current;
    } finally {
      isRefreshingRef.current = false;
    }
  }, []);

  async function logout() {
    await logoutPassenger();
    accountRef.current = null;
    setAccount(null);
    cacheAccount(null);
  }

  useEffect(() => {
    let active = true;

    async function initializeSession() {
      try {
        let currentAccount = await refreshAuthenticatedSession();
        if (currentAccount === null) {
          await new Promise((resolve) => window.setTimeout(resolve, 300));
          currentAccount = await getCurrentAccount();
        }

        if (active) {
          if (currentAccount !== null) {
            accountRef.current = currentAccount;
            setAccount(currentAccount);
            cacheAccount(currentAccount);
          } else if (!accountRef.current) {
            setAccount(null);
            cacheAccount(null);
          }
        }
      } catch {
        // Mantener el estado actual si la comprobación inicial falla por
        // una interrupción temporal de red.
        if (active) {
          setAccount((current) => {
            accountRef.current = current;
            return current;
          });
        }
      } finally {
        if (active) {
          setIsCheckingSession(false);
        }
      }
    }

    void initializeSession();

    const refreshOnVisibility = () => {
      if (document.visibilityState === 'visible') {
        void refreshSession();
      }
    };
    const refreshOnFocus = () => {
      void refreshSession();
    };
    const refreshOnPageShow = (event: PageTransitionEvent) => {
      if (event.persisted) {
        void refreshSession();
      }
    };

    document.addEventListener('visibilitychange', refreshOnVisibility);
    window.addEventListener('focus', refreshOnFocus);
    window.addEventListener('pageshow', refreshOnPageShow);

    return () => {
      active = false;
      document.removeEventListener('visibilitychange', refreshOnVisibility);
      window.removeEventListener('focus', refreshOnFocus);
      window.removeEventListener('pageshow', refreshOnPageShow);
    };
  }, [refreshSession]);

  return (
    <AuthContext.Provider value={{ account, isCheckingSession, refreshSession, logout }}>
      {children}
    </AuthContext.Provider>
  );
}
