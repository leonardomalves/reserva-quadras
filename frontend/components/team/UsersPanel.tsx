/**
 * @author      Leonardo Lima (KREV)
 * @github      https://github.com/leonardomalves
 *
 * @project     embarca-quadras
 * @file        components/team/UsersPanel.tsx
 * @description Admin-only panel to list team users, create them and change role or active state.
 *
 * Copyright (c) 2026 Leonardo Lima
 */

'use client';

import { useEffect, useRef, useState, type FormEvent } from 'react';

import { ApiError, createUser, listUsers, updateUser } from '@/lib/api';
import type { User, UserRole } from '@/lib/types';

const PASSWORD_MIN_LENGTH = 8;

const ROLE_LABEL: Record<UserRole, string> = {
  admin: 'Administrador',
  atendente: 'Atendente',
};

interface UsersPanelProps {
  token: string;
  /** Returns the message to show, or an empty string when the session was closed. */
  reportError: (error: unknown) => string;
}

/** First field message from a 422 validation_error, or the general message. */
function validationMessage(error: ApiError): string {
  const fields = error.details.fields;
  if (typeof fields === 'object' && fields !== null) {
    for (const value of Object.values(fields)) {
      if (typeof value === 'string') return value;
    }
  }
  return error.message;
}

export function UsersPanel({ token, reportError }: UsersPanelProps) {
  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [role, setRole] = useState<UserRole>('atendente');
  const [formError, setFormError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const creatingRef = useRef(false);

  const [busyId, setBusyId] = useState<number | null>(null);
  const busyRef = useRef(false);

  useEffect(() => {
    let active = true;
    listUsers(token)
      .then((data) => {
        if (active) setUsers(data.users);
      })
      .catch((err: unknown) => {
        if (active) setError(reportError(err));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
    // Loaded once per session token; reportError is stable.
  }, [token, reportError]);

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (creatingRef.current) return;

    const trimmedEmail = email.trim();
    if (trimmedEmail === '') {
      setFormError('Informe o e-mail do novo usuário.');
      return;
    }
    if (password.length < PASSWORD_MIN_LENGTH) {
      setFormError(`A senha precisa ter pelo menos ${PASSWORD_MIN_LENGTH} caracteres.`);
      return;
    }

    creatingRef.current = true;
    setCreating(true);
    setFormError(null);
    setNotice(null);
    try {
      const created = await createUser(token, { email: trimmedEmail, password, role });
      setUsers((current) => [...current, created]);
      setEmail('');
      setPassword('');
      setRole('atendente');
      setNotice(`Usuário criado: ${created.email}.`);
    } catch (err) {
      const message = reportError(err);
      if (message) {
        setFormError(err instanceof ApiError && err.status === 422 ? validationMessage(err) : message);
      }
    } finally {
      creatingRef.current = false;
      setCreating(false);
    }
  }

  async function changeUser(target: User, patch: { role?: UserRole; active?: boolean }, success: string) {
    if (busyRef.current) return;
    busyRef.current = true;
    setBusyId(target.id);
    setNotice(null);
    setError(null);
    try {
      const updated = await updateUser(token, target.id, patch);
      setUsers((current) =>
        current.map((user) => (user.id === updated.id ? { ...user, ...updated } : user)),
      );
      setNotice(success);
    } catch (err) {
      const message = reportError(err);
      if (message) setError(message);
    } finally {
      busyRef.current = false;
      setBusyId(null);
    }
  }

  return (
    <section className="panel" aria-labelledby="users-heading">
      <h2 id="users-heading">Usuários da equipe</h2>

      <div className="notice-region" role="status" aria-live="polite">
        {notice ? <p className="notice notice--success">{notice}</p> : null}
      </div>
      {error ? (
        <p className="field-error" role="alert">
          {error}
        </p>
      ) : null}

      {loading ? (
        <p className="muted" role="status">
          Carregando usuários…
        </p>
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">E-mail</th>
                <th scope="col">Papel</th>
                <th scope="col">Situação</th>
                <th scope="col">Ações</th>
              </tr>
            </thead>
            <tbody>
              {users.map((user) => (
                <tr key={user.id}>
                  <td>{user.email}</td>
                  <td>
                    <label className="sr-only" htmlFor={`role-${user.id}`}>
                      Papel de {user.email}
                    </label>
                    <select
                      id={`role-${user.id}`}
                      className="select-input"
                      value={user.role}
                      disabled={busyId === user.id}
                      onChange={(event) =>
                        void changeUser(
                          user,
                          { role: event.target.value as UserRole },
                          `Papel alterado para ${user.email}.`,
                        )
                      }
                    >
                      <option value="admin">{ROLE_LABEL.admin}</option>
                      <option value="atendente">{ROLE_LABEL.atendente}</option>
                    </select>
                  </td>
                  <td>{user.active === false ? 'Inativo' : 'Ativo'}</td>
                  <td>
                    <button
                      type="button"
                      className="button secondary small"
                      disabled={busyId === user.id}
                      aria-label={`${user.active === false ? 'Ativar' : 'Desativar'} ${user.email}`}
                      onClick={() =>
                        void changeUser(
                          user,
                          { active: user.active === false },
                          `${user.active === false ? 'Usuário ativado' : 'Usuário desativado'}: ${user.email}.`,
                        )
                      }
                    >
                      {user.active === false ? 'Ativar' : 'Desativar'}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <h3 className="subheading">Novo usuário</h3>
      <form className="form form--inline" onSubmit={handleCreate} noValidate>
        <label htmlFor="new-user-email" className="field-label">
          E-mail
        </label>
        <input
          id="new-user-email"
          className="text-input"
          type="email"
          autoComplete="off"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
        />

        <label htmlFor="new-user-password" className="field-label">
          Senha
        </label>
        <input
          id="new-user-password"
          className="text-input"
          type="password"
          autoComplete="new-password"
          value={password}
          aria-describedby="new-user-password-hint"
          onChange={(event) => setPassword(event.target.value)}
        />
        <p id="new-user-password-hint" className="muted">
          Mínimo de {PASSWORD_MIN_LENGTH} caracteres.
        </p>

        <label htmlFor="new-user-role" className="field-label">
          Papel
        </label>
        <select
          id="new-user-role"
          className="select-input"
          value={role}
          onChange={(event) => setRole(event.target.value as UserRole)}
        >
          <option value="atendente">{ROLE_LABEL.atendente}</option>
          <option value="admin">{ROLE_LABEL.admin}</option>
        </select>

        {formError ? (
          <p className="field-error" role="alert">
            {formError}
          </p>
        ) : null}

        <div className="dialog-actions">
          <button type="submit" className="button primary" disabled={creating}>
            {creating ? 'Criando…' : 'Criar usuário'}
          </button>
        </div>
      </form>
    </section>
  );
}
