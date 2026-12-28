/**
 * @author      Leonardo Lima (KREV)
 * @github      https://github.com/leonardomalves
 *
 * @project     embarca-quadras
 * @file        lib/api.ts
 * @description Typed HTTP client for the /api proxy. Maps every error shape of the contract to ApiError.
 *
 * Copyright (c) 2026 Leonardo Lima
 */

import type {
  ApiErrorBody,
  CreateReservationInput,
  CreateUserInput,
  LoginResponse,
  MeResponse,
  MyReservationsResponse,
  Reservation,
  ReservationsResponse,
  SlotsResponse,
  UpdateUserInput,
  User,
  UsersResponse,
} from '@/lib/types';

export const NETWORK_ERROR_CODE = 'network_error';
export const INVALID_RESPONSE_CODE = 'invalid_response';
export const UNAUTHORIZED_CODE = 'unauthorized';

const FALLBACK_MESSAGE = 'Algo inesperado aconteceu. Tente de novo.';

/** Message to show the person for any error thrown by the client. */
export function describeError(error: unknown): string {
  return error instanceof ApiError ? error.message : FALLBACK_MESSAGE;
}

/** True when the token is missing, invalid, expired or belongs to an inactive user. */
export function isUnauthorizedError(error: unknown): boolean {
  return error instanceof ApiError && (error.status === 401 || error.code === UNAUTHORIZED_CODE);
}

/** Error raised by the client. `status` is 0 when the request never got an HTTP response. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: Record<string, unknown>;

  constructor(status: number, code: string, message: string, details: Record<string, unknown> = {}) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'DELETE';
  body?: unknown;
  token?: string;
}

const DEFAULT_ERROR_MESSAGE = 'Não foi possível concluir a operação. Tente de novo.';

function isJsonResponse(response: Response): boolean {
  return (response.headers.get('content-type') ?? '').includes('application/json');
}

function isErrorBody(value: unknown): value is ApiErrorBody {
  if (typeof value !== 'object' || value === null || !('error' in value)) return false;
  const error = (value as { error: unknown }).error;
  return typeof error === 'object' && error !== null && typeof (error as { code?: unknown }).code === 'string';
}

/**
 * Calls the API through the `/api` proxy. Throws ApiError for network failures,
 * non-JSON responses and every non-2xx status.
 */
export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (options.body !== undefined) headers['Content-Type'] = 'application/json';
  if (options.token) headers.Authorization = `Bearer ${options.token}`;

  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method: options.method ?? 'GET',
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      credentials: 'same-origin',
      cache: 'no-store',
    });
  } catch {
    throw new ApiError(0, NETWORK_ERROR_CODE, 'Sem conexão com o servidor. Verifique a rede e tente de novo.');
  }

  if (!isJsonResponse(response)) {
    throw new ApiError(
      response.status,
      INVALID_RESPONSE_CODE,
      response.ok ? 'O servidor respondeu em formato inesperado.' : DEFAULT_ERROR_MESSAGE,
    );
  }

  let payload: unknown;
  try {
    payload = await response.json();
  } catch {
    throw new ApiError(response.status, INVALID_RESPONSE_CODE, 'O servidor respondeu em formato inesperado.');
  }

  if (!response.ok) {
    if (isErrorBody(payload)) {
      const { code, message, details } = payload.error;
      throw new ApiError(response.status, code, message || DEFAULT_ERROR_MESSAGE, details ?? {});
    }
    throw new ApiError(response.status, 'http_error', DEFAULT_ERROR_MESSAGE);
  }

  return payload as T;
}

/* Public endpoints */

export function getSlots(): Promise<SlotsResponse> {
  return request<SlotsResponse>('/slots');
}

export function createReservation(input: CreateReservationInput): Promise<Reservation> {
  return request<Reservation>('/reservations', { method: 'POST', body: input });
}

export function getMyReservations(): Promise<MyReservationsResponse> {
  return request<MyReservationsResponse>('/my-reservations');
}

/* Team endpoints */

export function login(email: string, password: string): Promise<LoginResponse> {
  return request<LoginResponse>('/auth/login', { method: 'POST', body: { email, password } });
}

export function getMe(token: string): Promise<MeResponse> {
  return request<MeResponse>('/auth/me', { token });
}

export function listReservations(token: string, date?: string): Promise<ReservationsResponse> {
  const query = date ? `?date=${encodeURIComponent(date)}` : '';
  return request<ReservationsResponse>(`/reservations${query}`, { token });
}

export function confirmReservation(token: string, id: string): Promise<Reservation> {
  return request<Reservation>(`/reservations/${encodeURIComponent(id)}/confirm`, { method: 'POST', token });
}

export function cancelReservation(token: string, id: string): Promise<Reservation> {
  return request<Reservation>(`/reservations/${encodeURIComponent(id)}`, { method: 'DELETE', token });
}

export function listUsers(token: string): Promise<UsersResponse> {
  return request<UsersResponse>('/users', { token });
}

export function createUser(token: string, input: CreateUserInput): Promise<User> {
  return request<User>('/users', { method: 'POST', body: input, token });
}

export function updateUser(token: string, id: number, input: UpdateUserInput): Promise<User> {
  return request<User>(`/users/${id}`, { method: 'PATCH', body: input, token });
}
