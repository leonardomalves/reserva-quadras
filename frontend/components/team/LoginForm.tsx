/**
 * @author      Leonardo Lima (KREV)
 * @github      https://github.com/leonardomalves
 *
 * @project     embarca-quadras
 * @file        components/team/LoginForm.tsx
 * @description Team sign-in form. Shows the same message for unknown e-mail, wrong password and inactive user.
 *
 * Copyright (c) 2026 Leonardo Lima
 */

'use client';

import Link from 'next/link';
import { useRef, useState, type FormEvent } from 'react';

import { ApiError, describeError, login } from '@/lib/api';
import type { User } from '@/lib/types';

const INVALID_CREDENTIALS_MESSAGE = 'E-mail ou senha inválidos.';

interface LoginFormProps {
  notice: string | null;
  onSuccess: (token: string, user: User) => void;
}

export function LoginForm({ notice, onSuccess }: LoginFormProps) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const submittingRef = useRef(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submittingRef.current) return;

    const trimmedEmail = email.trim();
    if (trimmedEmail === '' || password === '') {
      setError('Informe e-mail e senha.');
      return;
    }

    submittingRef.current = true;
    setSubmitting(true);
    setError(null);
    try {
      const response = await login(trimmedEmail, password);
      onSuccess(response.access_token, response.user);
    } catch (err) {
      if (err instanceof ApiError && err.code === 'invalid_credentials') {
        setError(INVALID_CREDENTIALS_MESSAGE);
      } else {
        setError(describeError(err));
      }
    } finally {
      submittingRef.current = false;
      setSubmitting(false);
    }
  }

  return (
    <main className="page page--narrow">
      <header className="page-header">
        <h1>Acesso da equipe</h1>
        <p className="page-subtitle">Entre para confirmar pagamentos e ver as reservas.</p>
      </header>

      <div className="notice-region" role="status" aria-live="polite">
        {notice ? <p className="notice notice--info">{notice}</p> : null}
      </div>

      <section className="panel" aria-labelledby="login-heading">
        <h2 id="login-heading">Entrar</h2>
        <form className="form" onSubmit={handleSubmit} noValidate>
          <label htmlFor="login-email" className="field-label">
            E-mail
          </label>
          <input
            id="login-email"
            className="text-input"
            type="email"
            autoComplete="username"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />

          <label htmlFor="login-password" className="field-label">
            Senha
          </label>
          <input
            id="login-password"
            className="text-input"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />

          {error ? (
            <p className="field-error" role="alert">
              {error}
            </p>
          ) : null}

          <div className="dialog-actions">
            <button type="submit" className="button primary" disabled={submitting}>
              {submitting ? 'Entrando…' : 'Entrar'}
            </button>
          </div>
        </form>
      </section>

      <p className="muted">
        <Link href="/">Voltar para a reserva de quadras</Link>
      </p>
    </main>
  );
}
