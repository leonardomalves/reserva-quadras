/**
 * @author      Leonardo Lima (KREV)
 * @github      https://github.com/leonardomalves
 *
 * @project     embarca-quadras
 * @file        tests/customer-booking.test.tsx
 * @description Tests of the customer screen against a simulated API contract: CA1, CA2, CA4, CA8, CA9 and slot_taken.
 *
 * Copyright (c) 2026 Leonardo Lima
 */

import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { CustomerBooking } from '@/components/customer/CustomerBooking';

import {
  bodyOf,
  errorResponse,
  jsonResponse,
  reservationFixture,
  routeFetch,
  slotsResponse,
  type Route,
} from './helpers';

function renderCustomer(routes: Record<string, Route>) {
  const fetchMock = routeFetch(routes);
  vi.stubGlobal('fetch', fetchMock);
  render(<CustomerBooking />);
  return fetchMock;
}

function postCalls(fetchMock: ReturnType<typeof vi.fn>): RequestInit[] {
  return fetchMock.mock.calls
    .map((call) => call[1] as RequestInit | undefined)
    .filter((init): init is RequestInit => init?.method === 'POST');
}

function courtGroup(name: string): HTMLElement {
  return screen.getByRole('group', { name });
}

async function findCourtGroup(name: string): Promise<HTMLElement> {
  return screen.findByRole('group', { name });
}

async function openSlot(user: ReturnType<typeof userEvent.setup>, court: string, range: RegExp) {
  const group = await findCourtGroup(court);
  await user.click(within(group).getByRole('button', { name: range }));
  return screen.findByRole('dialog');
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('CustomerBooking', () => {
  it('CA1 mostra os 14 horários de amanhã por quadra, livres ou ocupados, com a data vinda da API', async () => {
    renderCustomer({
      'GET /api/slots': () => jsonResponse(200, slotsResponse({ 1: [19] })),
      'GET /api/my-reservations': () => jsonResponse(200, { reservations: [] }),
    });

    const quadra1 = await screen.findByRole('group', { name: 'Quadra 1' });
    const quadra2 = screen.getByRole('group', { name: 'Quadra 2' });

    expect(within(quadra1).getAllByRole('button')).toHaveLength(14);
    expect(within(quadra2).getAllByRole('button')).toHaveLength(14);
    expect(within(quadra1).getByRole('button', { name: /19h às 20h: ocupado/ })).toBeDisabled();
    expect(within(quadra1).getByText('Ocupado')).toBeInTheDocument();
    expect(within(quadra1).getAllByText('Livre')).toHaveLength(13);
    expect(screen.getByText(/2 de janeiro de 2030/)).toBeInTheDocument();
  });

  it('CA2 não envia reserva sem nome e mostra o erro na tela', async () => {
    const fetchMock = renderCustomer({
      'GET /api/slots': () => jsonResponse(200, slotsResponse()),
      'GET /api/my-reservations': () => jsonResponse(200, { reservations: [] }),
      'POST /api/reservations': () => jsonResponse(201, reservationFixture()),
    });
    const user = userEvent.setup();

    const dialog = await openSlot(user, 'Quadra 1', /08h às 09h: livre/);
    await user.click(within(dialog).getByRole('button', { name: 'Reservar' }));

    expect(within(dialog).getByRole('alert')).toHaveTextContent('Informe seu nome para reservar.');
    expect(postCalls(fetchMock)).toHaveLength(0);
  });

  it('CA2 envia o nome aparado nas pontas e mostra a reserva com a contagem de pagamento', async () => {
    const fetchMock = renderCustomer({
      'GET /api/slots': () => jsonResponse(200, slotsResponse()),
      'GET /api/my-reservations': () => jsonResponse(200, { reservations: [] }),
      'POST /api/reservations': () =>
        jsonResponse(201, reservationFixture({ hour: 8, customer_name: 'Ana', status: 'pending' })),
    });
    const user = userEvent.setup();

    const dialog = await openSlot(user, 'Quadra 1', /08h às 09h: livre/);
    await user.type(within(dialog).getByLabelText('Seu nome'), '   Ana  ');
    await user.click(within(dialog).getByRole('button', { name: 'Reservar' }));

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    const [post] = postCalls(fetchMock);
    expect(bodyOf(post as RequestInit)).toEqual({
      court_id: 1,
      date: '2030-01-02',
      hour: 8,
      customer_name: 'Ana',
      confirm_multiple: false,
    });
    expect(screen.getByRole('status')).toHaveTextContent('Horário reservado: Quadra 1, 08h às 09h');
    expect(screen.getByRole('timer')).toHaveTextContent(/\d{2}:\d{2}/);
  });

  it('impede envio duplo: submissões repetidas geram uma única requisição', async () => {
    let release: (value: Response) => void = () => undefined;
    const fetchMock = renderCustomer({
      'GET /api/slots': () => jsonResponse(200, slotsResponse()),
      'GET /api/my-reservations': () => jsonResponse(200, { reservations: [] }),
      'POST /api/reservations': () =>
        new Promise<Response>((resolve) => {
          release = resolve;
        }),
    });
    const user = userEvent.setup();

    const dialog = await openSlot(user, 'Quadra 2', /10h às 11h: livre/);
    await user.type(within(dialog).getByLabelText('Seu nome'), 'Bia');
    const form = dialog.querySelector('form') as HTMLFormElement;
    fireEvent.submit(form);
    fireEvent.submit(form);

    expect(postCalls(fetchMock)).toHaveLength(1);
    release(jsonResponse(201, reservationFixture({ id: 'res-9', court_id: 2, court_name: 'Quadra 2', hour: 10 })));
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    expect(postCalls(fetchMock)).toHaveLength(1);
  });

  it('CA8 com reserva ativa no dia, alerta e não grava nada antes da confirmação', async () => {
    const fetchMock = renderCustomer({
      'GET /api/slots': () => jsonResponse(200, slotsResponse({ 1: [19] })),
      'GET /api/my-reservations': () => jsonResponse(200, { reservations: [reservationFixture()] }),
      'POST /api/reservations': (_url, init) => {
        if (bodyOf(init).confirm_multiple === true) {
          return jsonResponse(201, reservationFixture({ id: 'res-2', court_id: 2, court_name: 'Quadra 2', hour: 19 }));
        }
        return errorResponse(409, 'multiple_confirmation_required', 'Você já tem reserva neste dia.', {
          same_hour: true,
          reservations: [{ court_name: 'Quadra 1', hour: 19 }],
        });
      },
    });
    const user = userEvent.setup();

    const dialog = await openSlot(user, 'Quadra 2', /19h às 20h: livre/);
    await user.type(within(dialog).getByLabelText('Seu nome'), 'Ana');
    await user.click(within(dialog).getByRole('button', { name: 'Reservar' }));

    const alert = await screen.findByRole('dialog', { name: 'Você já tem reserva neste dia' });
    expect(within(alert).getByText('Atenção: você já tem uma reserva neste mesmo horário.')).toBeInTheDocument();
    expect(within(alert).getByText(/Quadra 1, 19h às 20h/)).toBeInTheDocument();
    expect(postCalls(fetchMock)).toHaveLength(1);
    expect(within(screen.getByRole('list', { name: 'Minhas reservas' })).getAllByRole('listitem')).toHaveLength(1);

    await user.click(within(alert).getByRole('button', { name: 'Cancelar' }));
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(postCalls(fetchMock)).toHaveLength(1);
  });

  it('CA9 após confirmar, o cliente fica com as duas reservas, inclusive no mesmo horário', async () => {
    renderCustomer({
      'GET /api/slots': () => jsonResponse(200, slotsResponse({ 1: [19] })),
      'GET /api/my-reservations': () => jsonResponse(200, { reservations: [reservationFixture()] }),
      'POST /api/reservations': (_url, init) => {
        if (bodyOf(init).confirm_multiple === true) {
          return jsonResponse(201, reservationFixture({ id: 'res-2', court_id: 2, court_name: 'Quadra 2', hour: 19 }));
        }
        return errorResponse(409, 'multiple_confirmation_required', 'Você já tem reserva neste dia.', {
          same_hour: true,
          reservations: [{ court_name: 'Quadra 1', hour: 19 }],
        });
      },
    });
    const user = userEvent.setup();

    const dialog = await openSlot(user, 'Quadra 2', /19h às 20h: livre/);
    await user.type(within(dialog).getByLabelText('Seu nome'), 'Ana');
    await user.click(within(dialog).getByRole('button', { name: 'Reservar' }));
    const confirm = await screen.findByRole('dialog', { name: 'Você já tem reserva neste dia' });
    await user.click(within(confirm).getByRole('button', { name: 'Reservar também' }));

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    const cards = within(screen.getByRole('list', { name: 'Minhas reservas' })).getAllByRole('listitem');
    expect(cards).toHaveLength(2);
    expect(cards[0]).toHaveTextContent('Quadra 2, 19h às 20h');
    expect(cards[1]).toHaveTextContent('Quadra 1, 19h às 20h');
  });

  it('slot_taken avisa, atualiza a grade e não grava a reserva', async () => {
    let slotCalls = 0;
    const fetchMock = renderCustomer({
      'GET /api/slots': () => {
        slotCalls += 1;
        return jsonResponse(200, slotsResponse(slotCalls === 1 ? {} : { 1: [8] }));
      },
      'GET /api/my-reservations': () => jsonResponse(200, { reservations: [] }),
      'POST /api/reservations': () => errorResponse(409, 'slot_taken', 'Horário ocupado.'),
    });
    const user = userEvent.setup();

    const dialog = await openSlot(user, 'Quadra 1', /08h às 09h: livre/);
    await user.type(within(dialog).getByLabelText('Seu nome'), 'Caio');
    await user.click(within(dialog).getByRole('button', { name: 'Reservar' }));

    expect(await screen.findByText(/acabou de ser reservado/)).toBeInTheDocument();
    await waitFor(() =>
      expect(within(courtGroup('Quadra 1')).getByRole('button', { name: /08h às 09h: ocupado/ })).toBeDisabled(),
    );
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(postCalls(fetchMock)).toHaveLength(1);
    expect(screen.getByText('Você não tem reservas ativas para amanhã.')).toBeInTheDocument();
  });

  it('CA4 ao zerar a contagem, remove a reserva da lista e atualiza a grade', async () => {
    let mineCalls = 0;
    let slotCalls = 0;
    renderCustomer({
      'GET /api/slots': () => {
        slotCalls += 1;
        return jsonResponse(200, slotsResponse());
      },
      'GET /api/my-reservations': () => {
        mineCalls += 1;
        if (mineCalls > 1) return jsonResponse(200, { reservations: [] });
        return jsonResponse(200, {
          reservations: [reservationFixture({ expires_at: new Date(Date.now() + 1500).toISOString(), server_time: undefined })],
        });
      },
    });

    expect(await screen.findByText('Quadra 1, 19h às 20h')).toBeInTheDocument();
    expect(screen.getByRole('timer')).toHaveTextContent(/\d{2}:\d{2}/);

    await waitFor(() => expect(screen.queryByText('Quadra 1, 19h às 20h')).not.toBeInTheDocument(), { timeout: 6000 });
    expect(screen.getByRole('status')).toHaveTextContent('voltou a ficar livre');
    expect(slotCalls).toBeGreaterThanOrEqual(2);
  });

  it('CA4 ao zerar a contagem de uma reserva já paga, mostra a confirmação', async () => {
    let mineCalls = 0;
    renderCustomer({
      'GET /api/slots': () => jsonResponse(200, slotsResponse()),
      'GET /api/my-reservations': () => {
        mineCalls += 1;
        return jsonResponse(200, {
          reservations: [
            reservationFixture({
              status: mineCalls > 1 ? 'confirmed' : 'pending',
              expires_at: new Date(Date.now() + 1500).toISOString(),
              server_time: undefined,
            }),
          ],
        });
      },
    });

    expect(await screen.findByText(/Pagamento confirmado: Quadra 1/, undefined, { timeout: 6000 })).toBeInTheDocument();
    expect(screen.queryByText(/voltou a ficar livre/)).not.toBeInTheDocument();
  });

  it('mostra erro com nova tentativa quando a grade não carrega', async () => {
    let slotCalls = 0;
    renderCustomer({
      'GET /api/slots': () => {
        slotCalls += 1;
        return slotCalls === 1 ? errorResponse(500, 'http_error', 'Erro no servidor.') : jsonResponse(200, slotsResponse());
      },
      'GET /api/my-reservations': () => jsonResponse(200, { reservations: [] }),
    });
    const user = userEvent.setup();

    expect(await screen.findByText('Erro no servidor.')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Tentar de novo' }));
    expect(await screen.findByRole('group', { name: 'Quadra 1' })).toBeInTheDocument();
  });
});
