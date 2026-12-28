/**
 * @author      Leonardo Lima (KREV)
 * @github      https://github.com/leonardomalves
 *
 * @project     embarca-quadras
 * @file        tests/helpers.ts
 * @description Shared fixtures and a fetch router that simulates the API contract in tests.
 *
 * Copyright (c) 2026 Leonardo Lima
 */

import { vi } from 'vitest';

import type { CourtSlots, Reservation, SlotsResponse, User } from '@/lib/types';

export const TOMORROW = '2030-01-02';

export function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json' },
  });
}

export function errorResponse(status: number, code: string, message: string, details: object = {}): Response {
  return jsonResponse(status, { error: { code, message, details } });
}

/** Courts 1 and 2 with hours 8 to 21; `taken` lists the occupied hours of each court. */
export function slotsResponse(taken: Partial<Record<number, number[]>> = {}): SlotsResponse {
  const courts: CourtSlots[] = [1, 2].map((id) => ({
    id,
    name: `Quadra ${id}`,
    slots: Array.from({ length: 14 }, (_, index) => {
      const hour = 8 + index;
      return { hour, available: !(taken[id] ?? []).includes(hour) };
    }),
  }));
  return { date: TOMORROW, courts };
}

export function reservationFixture(overrides: Partial<Reservation> = {}): Reservation {
  return {
    id: 'res-1',
    court_id: 1,
    court_name: 'Quadra 1',
    date: TOMORROW,
    hour: 19,
    customer_name: 'Ana',
    status: 'pending',
    expires_at: '2030-01-01T15:10:00Z',
    server_time: '2030-01-01T15:00:00Z',
    ...overrides,
  };
}

export const ATTENDANT: User = { id: 2, email: 'atendente@quadras.example', role: 'atendente' };
export const ADMIN: User = { id: 1, email: 'admin@quadras.example', role: 'admin' };

export type Route = (url: string, init: RequestInit) => Response | Promise<Response>;

/** Routes fetch calls by path and method; unknown routes fail the test loudly. */
export function routeFetch(routes: Record<string, Route>): ReturnType<typeof vi.fn> {
  return vi.fn(async (input: string | URL | Request, init: RequestInit = {}) => {
    const url = typeof input === 'string' ? input : input.toString();
    const method = (init.method ?? 'GET').toUpperCase();
    const key = `${method} ${url.split('?')[0]}`;
    const route = routes[key];
    if (!route) throw new Error(`Rota não simulada: ${key}`);
    return route(url, init);
  });
}

export function bodyOf(init: RequestInit): Record<string, unknown> {
  const parsed: unknown = typeof init.body === 'string' ? JSON.parse(init.body) : {};
  return typeof parsed === 'object' && parsed !== null ? (parsed as Record<string, unknown>) : {};
}
