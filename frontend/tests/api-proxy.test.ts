/**
 * @author      Leonardo Lima (KREV)
 * @github      https://github.com/leonardomalves
 *
 * @project     embarca-quadras
 * @file        tests/api-proxy.test.ts
 * @description Tests of the /api proxy route: prefix removal, method, body, Authorization, Cookie and Set-Cookie preservation, and 502 when the API is down.
 *
 * @vitest-environment node
 * Copyright (c) 2026 Leonardo Lima
 */

import { NextRequest } from 'next/server';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { GET, POST } from '@/app/api/[...path]/route';

const params = (path: string[]) => ({ params: Promise.resolve({ path }) });

beforeEach(() => {
  process.env.API_INTERNAL_URL = 'http://api.test:8000';
});

afterEach(() => {
  vi.unstubAllGlobals();
  delete process.env.API_INTERNAL_URL;
});

describe('proxy /api', () => {
  it('CA6 repassa método, corpo, Authorization e Cookie sem o prefixo /api e devolve Set-Cookie', async () => {
    const fetchMock = vi.fn(async () => {
      const headers = new Headers({ 'content-type': 'application/json' });
      headers.append('set-cookie', 'client_id=abc; Path=/; HttpOnly; SameSite=Lax');
      headers.append('set-cookie', 'other=1; Path=/');
      return new Response('{"id":"res-1"}', { status: 201, headers });
    });
    vi.stubGlobal('fetch', fetchMock);

    const request = new NextRequest('http://localhost:3000/api/reservations?x=1', {
      method: 'POST',
      headers: {
        'content-type': 'application/json',
        authorization: 'Bearer tok',
        cookie: 'client_id=abc',
        'x-ignored': 'nao-repassar',
      },
      body: '{"hour":19}',
    });

    const response = await POST(request, params(['reservations']));

    const [target, init] = fetchMock.mock.calls[0] as unknown as [URL, RequestInit];
    expect(target.toString()).toBe('http://api.test:8000/reservations?x=1');
    expect(init.method).toBe('POST');
    const forwarded = new Headers(init.headers);
    expect(forwarded.get('authorization')).toBe('Bearer tok');
    expect(forwarded.get('cookie')).toBe('client_id=abc');
    expect(forwarded.get('x-ignored')).toBeNull();
    expect(new TextDecoder().decode(init.body as ArrayBuffer)).toBe('{"hour":19}');

    expect(response.status).toBe(201);
    expect(await response.json()).toEqual({ id: 'res-1' });
    expect(response.headers.getSetCookie()).toEqual([
      'client_id=abc; Path=/; HttpOnly; SameSite=Lax',
      'other=1; Path=/',
    ]);
  });

  it('API fora do ar vira 502 com erro no formato do contrato', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => {
        throw new TypeError('connect ECONNREFUSED');
      }),
    );

    const request = new NextRequest('http://localhost:3000/api/slots');
    const response = await GET(request, params(['slots']));

    expect(response.status).toBe(502);
    expect(await response.json()).toMatchObject({ error: { code: 'upstream_unavailable' } });
  });
});
