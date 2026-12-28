/**
 * @author      Leonardo Lima (KREV)
 * @github      https://github.com/leonardomalves
 *
 * @project     embarca-quadras
 * @file        components/team/TeamPanel.tsx
 * @description Team area shell: restores the sessionStorage token, shows login, and sends 401 responses back to login.
 *
 * Copyright (c) 2026 Leonardo Lima
 */

'use client';

import Link from 'next/link';
import { useCallback, useEffect, useState } from 'react';

import { describeError, getMe, isUnauthorizedError } from '@/lib/api';
import { clearToken, getStoredToken, storeToken } from '@/lib/session';
import type { User, UserRole } from '@/lib/types';

import { LoginForm } from './LoginForm';
import { ReservationsPanel } from './ReservationsPanel';
import { UsersPanel } from './UsersPanel';

const SESSION_EXPIRED_MESSAGE = 'Sua sessão expirou. Entre novamente.';
const ROLE_LABEL: Record<UserRole, string> = {
  admin: 'Administrador',
  atendente: 'Atendente',
};

interface Session {
  token: string;
  user: User;
}

export function TeamPanel() {
  const [session, setSession] = useState<Session | null>(null);
  const [checking, setChecking] = useState(true);
  const [notice, setNotice] = useState<string | null>(null);

  const closeSession = useCallback((message: string | null) => {
    clearToken();
    setSession(null);
    setNotice(message);
  }, []);

  /** Shows the message for an error, or closes the session and returns '' on 401. */
  const reportError = useCallback(
    (error: unknown): string => {
      if (isUnauthorizedError(error)) {
        closeSession(SESSION_EXPIRED_MESSAGE);
        return '';
      }
      return describeError(error);
    },
    [closeSession],
  );

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      setChecking(false);
      return;
    }
    let active = true;
    getMe(token)
      .then((data) => {
        if (active) setSession({ token, user: data.user });
      })
      .catch((error: unknown) => {
        if (!active) return;
        if (isUnauthorizedError(error)) {
          clearToken();
          setNotice(SESSION_EXPIRED_MESSAGE);
        } else {
          setNotice('Não foi possível verificar sua sessão agora. Entre novamente se preciso.');
        }
      })
      .finally(() => {
        if (active) setChecking(false);
      });
    return () => {
      active = false;
    };
  }, []);

  function handleLogin(token: string, user: User) {
    storeToken(token);
    setNotice(null);
    setSession({ token, user });
  }

  if (checking) {
    return (
      <main className="page page--narrow">
        <p role="status">Verificando sessão…</p>
      </main>
    );
  }

  if (!session) {
    return <LoginForm notice={notice} onSuccess={handleLogin} />;
  }

  const { token, user } = session;
  const isAdmin = user.role === 'admin';

  return (
    <main className="page">
      <header className="page-header page-header--row">
        <div>
          <h1>Equipe da reserva</h1>
          <p className="page-subtitle">
            {user.email} · {ROLE_LABEL[user.role]}
          </p>
        </div>
        <button type="button" className="button secondary" onClick={() => closeSession(null)}>
          Sair
        </button>
      </header>

      <ReservationsPanel token={token} isAdmin={isAdmin} reportError={reportError} />

      {isAdmin ? <UsersPanel token={token} reportError={reportError} /> : null}

      <p className="muted">
        <Link href="/">Voltar para a reserva de quadras</Link>
      </p>
    </main>
  );
}
