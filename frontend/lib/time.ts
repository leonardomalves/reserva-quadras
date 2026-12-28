/**
 * @author      Leonardo Lima (KREV)
 * @github      https://github.com/leonardomalves
 *
 * @project     embarca-quadras
 * @file        lib/time.ts
 * @description Date and time helpers. Calendar dates stay as YYYY-MM-DD strings from the API, and countdowns are corrected by the server clock.
 *
 * Copyright (c) 2026 Leonardo Lima
 */

const DATE_PATTERN = /^(\d{4})-(\d{2})-(\d{2})$/;

/**
 * Formats a YYYY-MM-DD date from the API in pt-BR without a timezone shift:
 * the calendar day is built in UTC, so it never moves to the previous day.
 */
export function formatCalendarDate(isoDate: string): string {
  const match = DATE_PATTERN.exec(isoDate);
  if (!match) return isoDate;
  const [, year, month, day] = match;
  const date = new Date(Date.UTC(Number(year), Number(month) - 1, Number(day)));
  return new Intl.DateTimeFormat('pt-BR', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(date);
}

/** Label of the one-hour slot that starts at `hour`, e.g. "19h às 20h". */
export function formatHourRange(hour: number): string {
  return `${pad(hour)}h às ${pad(hour + 1)}h`;
}

export function formatStartHour(hour: number): string {
  return `${pad(hour)}h`;
}

function pad(value: number): string {
  return String(value).padStart(2, '0');
}

/**
 * Offset in ms between the server clock and this browser's clock, taken from `server_time`.
 * Adding it to Date.now() gives the server's current instant.
 */
export function computeServerOffset(serverTime: string, localNowMs: number = Date.now()): number {
  const serverMs = Date.parse(serverTime);
  return Number.isNaN(serverMs) ? 0 : serverMs - localNowMs;
}

/** Remaining milliseconds until `expiresAt`, measured on the server clock. */
export function remainingMs(expiresAt: string, serverOffsetMs: number, localNowMs: number = Date.now()): number {
  const expiresMs = Date.parse(expiresAt);
  if (Number.isNaN(expiresMs)) return 0;
  return expiresMs - (localNowMs + serverOffsetMs);
}

/** Formats a remaining time as mm:ss, never below zero. */
export function formatCountdown(ms: number): string {
  const totalSeconds = Math.max(0, Math.ceil(ms / 1000));
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${pad(minutes)}:${pad(seconds)}`;
}
