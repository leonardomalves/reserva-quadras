/**
 * @author      Leonardo Lima (KREV)
 * @github      https://github.com/leonardomalves
 *
 * @project     embarca-quadras
 * @file        lib/types.ts
 * @description Types of the HTTP contract in docs/ESPECIFICACAO.md (Contrato HTTP).
 *
 * Copyright (c) 2026 Leonardo Lima
 */

export type ReservationStatus = 'pending' | 'confirmed' | 'expired' | 'cancelled';

/** Reservation object returned by the API. Dates are YYYY-MM-DD; instants are ISO 8601 UTC. */
export interface Reservation {
  id: string;
  court_id: number;
  court_name: string;
  date: string;
  hour: number;
  customer_name: string;
  status: ReservationStatus;
  expires_at: string;
  /** Present on POST /reservations; used to correct the local clock. */
  server_time?: string;
}

export interface SlotState {
  hour: number;
  available: boolean;
}

export interface CourtSlots {
  id: number;
  name: string;
  slots: SlotState[];
}

export interface SlotsResponse {
  date: string;
  courts: CourtSlots[];
}

export interface MyReservationsResponse {
  reservations: Reservation[];
}

export interface ReservationsResponse {
  reservations: Reservation[];
}

export interface CreateReservationInput {
  court_id: number;
  date: string;
  hour: number;
  customer_name: string;
  confirm_multiple?: boolean;
}

export type UserRole = 'admin' | 'atendente';

export interface User {
  id: number;
  email: string;
  role: UserRole;
  active?: boolean;
}

export interface LoginResponse {
  access_token: string;
  user: User;
}

export interface MeResponse {
  user: User;
}

export interface UsersResponse {
  users: User[];
}

export interface CreateUserInput {
  email: string;
  password: string;
  role: UserRole;
}

export interface UpdateUserInput {
  role?: UserRole;
  active?: boolean;
}

/** Details of multiple_confirmation_required (409). */
export interface MultipleConfirmationDetails {
  same_hour: boolean;
  reservations: { court_name: string; hour: number }[];
}

/** Details of validation_error (422). */
export interface ValidationDetails {
  fields?: Record<string, string>;
}

export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    details?: Record<string, unknown>;
  };
}
