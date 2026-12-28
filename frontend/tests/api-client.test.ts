/**
 * @author      Leonardo Lima (KREV)
 * @github      https://github.com/leonardomalves
 *
 * @project     embarca-quadras
 * @file        tests/api-client.test.ts
 * @description Tests of the typed client: contract error shape, network failure, non-JSON responses, and slot_taken details.
 *
 * Copyright (c) 2026 Leonardo Lima
 */

import { afterEach, describe, expect, it, vi } from 'vitest';

import { ApiError, createReservation, describeError, getSlots, isUnauthorizedError } from '@/lib/api';

import { errorResponse, jsonResponse } from './helpers';

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('api client', () => {
  it('mapeia o erro do contrato preservando code, message e details', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () =>
        errorResponse(409, 'multiple_confirmation_required', 'Você já tem reserva neste dia.', {
          same_hour: true,
          reservations: [{ court_name: 'Quadra 1', hour: 19 }],
        }),
      ),
    );

    const error = await createReservation({
      court_id: 1,
      date: '2030-01-02',
      hour: 19,
      customer_name: 'Ana',
    }).catch((err: unknown) => err);

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({
      status: 409,
      code: 'multiple_confirmation_required',
      message: 'Você já tem reserva neste dia.',
      details: { same_hour: true, reservations: [{ court_name: 'Quadra 1', hour: 19 }] },
    });
  });

  it('falha de rede vira ApiError network_error com mensagem em português', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => {
        throw new TypeError('Failed to fetch');
      }),
    );

    const error = await getSlots().catch((err: unknown) => err);

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 0, code: 'network_error' });
    expect(describeError(error)).toBe('Sem conexão com o servidor. Verifique a rede e tente de novo.');
  });

  it('resposta que não é JSON vira invalid_response, mesmo com status de erro', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response('<html>Bad Gateway</html>', { status: 502, headers: { 'content-type': 'text/html' } })),
    );

    const error = await getSlots().catch((err: unknown) => err);

    expect(error).toMatchObject({ status: 502, code: 'invalid_response' });
  });

  it('resposta JSON malformada vira invalid_response', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response('{não é json', { status: 200, headers: { 'content-type': 'application/json' } })),
    );

    const error = await getSlots().catch((err: unknown) => err);

    expect(error).toMatchObject({ status: 200, code: 'invalid_response' });
  });

  it('erro sem corpo do contrato vira http_error com mensagem genérica', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => jsonResponse(500, { detail: 'x' })));

    const error = await getSlots().catch((err: unknown) => err);

    expect(error).toMatchObject({ status: 500, code: 'http_error' });
    expect(describeError(error)).toBe('Não foi possível concluir a operação. Tente de novo.');
  });

  it('CA6 reconhece 401 como sessão inválida, mas não 403', () => {
    expect(isUnauthorizedError(new ApiError(401, 'unauthorized', 'x'))).toBe(true);
    expect(isUnauthorizedError(new ApiError(403, 'forbidden', 'x'))).toBe(false);
  });

  it('envia o token como Bearer e o corpo em JSON', async () => {
    const fetchMock = vi.fn(async () => jsonResponse(201, { id: 'res-1' }));
    vi.stubGlobal('fetch', fetchMock);

    const { request } = await import('@/lib/api');
    await request('/reservations', { method: 'POST', token: 'abc', body: { hour: 8 } });

    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe('/api/reservations');
    expect(init.method).toBe('POST');
    expect(init.body).toBe('{"hour":8}');
    expect(new Headers(init.headers).get('Authorization')).toBe('Bearer abc');
  });
});
