/**
 * @author      Leonardo Lima (KREV)
 * @github      https://github.com/leonardomalves
 *
 * @project     embarca-quadras
 * @file        tests/team-panel.test.tsx
 * @description Tests of /equipe: role visibility (admin and atendente), login, and return to login on 401.
 *
 * Copyright (c) 2026 Leonardo Lima
 */

import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { TeamPanel } from '@/components/team/TeamPanel';

import {
  ADMIN,
  ATTENDANT,
  errorResponse,
  jsonResponse,
  reservationFixture,
  routeFetch,
  slotsResponse,
  type Route,
} from './helpers';

function teamRoutes(me: Route, extra: Record<string, Route> = {}): Record<string, Route> {
  return {
    'GET /api/auth/me': me,
    'GET /api/slots': () => jsonResponse(200, slotsResponse()),
    'GET /api/reservations': () => jsonResponse(200, { reservations: [reservationFixture()] }),
    'GET /api/users': () =>
      jsonResponse(200, {
        users: [
          { id: 1, email: ADMIN.email, role: 'admin', active: true },
          { id: 2, email: ATTENDANT.email, role: 'atendente', active: true },
        ],
      }),
    ...extra,
  };
}

function signedInAs(user: typeof ADMIN | typeof ATTENDANT, routes: Record<string, Route> = {}) {
  window.sessionStorage.setItem('embarca-quadras.team-token', 'token-de-teste');
  const fetchMock = routeFetch(teamRoutes(() => jsonResponse(200, { user }), routes));
  vi.stubGlobal('fetch', fetchMock);
  render(<TeamPanel />);
  return fetchMock;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('TeamPanel', () => {
  it('CA6 atendente confirma pagamento, mas não vê cancelar nem gerir usuários', async () => {
    const fetchMock = signedInAs(ATTENDANT);

    expect(await screen.findByRole('button', { name: /Confirmar pagamento de Ana/ })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Cancelar reserva de/ })).not.toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'Usuários da equipe' })).not.toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([url]) => String(url).startsWith('/api/users'))).toBe(false);
  });

  it('CA6 admin vê cancelar reserva e gerir usuários', async () => {
    const fetchMock = signedInAs(ADMIN);

    expect(await screen.findByRole('button', { name: /Cancelar reserva de Ana/ })).toBeInTheDocument();
    const users = await screen.findByRole('heading', { name: 'Usuários da equipe' });
    expect(users).toBeInTheDocument();
    expect(await screen.findByRole('combobox', { name: `Papel de ${ATTENDANT.email}` })).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([url]) => String(url).startsWith('/api/users'))).toBe(true);
  });

  it('CA6 token expirado (401) volta ao login com aviso e limpa a sessão', async () => {
    window.sessionStorage.setItem('embarca-quadras.team-token', 'token-expirado');
    vi.stubGlobal(
      'fetch',
      routeFetch({
        'GET /api/auth/me': () => errorResponse(401, 'unauthorized', 'Token inválido ou expirado.'),
      }),
    );
    render(<TeamPanel />);

    expect(await screen.findByRole('heading', { name: 'Entrar' })).toBeInTheDocument();
    expect(screen.getByRole('status')).toHaveTextContent('Sua sessão expirou. Entre novamente.');
    expect(window.sessionStorage.getItem('embarca-quadras.team-token')).toBeNull();
  });

  it('CA6 401 durante a lista de reservas também volta ao login', async () => {
    window.sessionStorage.setItem('embarca-quadras.team-token', 'token-valido-agora-expirado');
    vi.stubGlobal(
      'fetch',
      routeFetch(
        teamRoutes(() => jsonResponse(200, { user: ATTENDANT }), {
          'GET /api/reservations': () => errorResponse(401, 'unauthorized', 'Token inválido ou expirado.'),
        }),
      ),
    );
    render(<TeamPanel />);

    expect(await screen.findByRole('heading', { name: 'Entrar' })).toBeInTheDocument();
    expect(window.sessionStorage.getItem('embarca-quadras.team-token')).toBeNull();
  });

  it('login com credenciais erradas mostra a mesma mensagem genérica e guarda o token ao entrar', async () => {
    const user = userEvent.setup();
    let attempt = 0;
    vi.stubGlobal(
      'fetch',
      routeFetch({
        'POST /api/auth/login': () => {
          attempt += 1;
          if (attempt === 1) return errorResponse(401, 'invalid_credentials', 'Credenciais inválidas.');
          return jsonResponse(200, { access_token: 'novo-token', user: ATTENDANT });
        },
        'GET /api/slots': () => jsonResponse(200, slotsResponse()),
        'GET /api/reservations': () => jsonResponse(200, { reservations: [] }),
      }),
    );
    render(<TeamPanel />);

    await user.type(screen.getByLabelText('E-mail'), ATTENDANT.email);
    await user.type(screen.getByLabelText('Senha'), 'errada');
    await user.click(screen.getByRole('button', { name: 'Entrar' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('E-mail ou senha inválidos.');
    expect(window.sessionStorage.getItem('embarca-quadras.team-token')).toBeNull();

    await user.clear(screen.getByLabelText('Senha'));
    await user.type(screen.getByLabelText('Senha'), 'certa-123');
    await user.click(screen.getByRole('button', { name: 'Entrar' }));

    expect(await screen.findByRole('heading', { name: 'Reservas' })).toBeInTheDocument();
    expect(window.sessionStorage.getItem('embarca-quadras.team-token')).toBe('novo-token');
    await waitFor(() => expect(screen.getByText('Nenhuma reserva para esta data.')).toBeInTheDocument());
  });

  it('confirmar pagamento atualiza a linha da reserva e mostra aviso', async () => {
    const user = userEvent.setup();
    signedInAs(ATTENDANT, {
      'POST /api/reservations/res-1/confirm': () =>
        jsonResponse(200, reservationFixture({ status: 'confirmed' })),
    });

    const table = await screen.findByRole('table');
    await user.click(within(table).getByRole('button', { name: 'Confirmar pagamento de Ana' }));

    expect(await screen.findByText(/Pagamento confirmado: Ana/)).toBeInTheDocument();
    expect(within(table).getByText('Confirmada')).toBeInTheDocument();
    expect(within(table).queryByRole('button', { name: 'Confirmar pagamento de Ana' })).not.toBeInTheDocument();
  });
});
