/**
 * @author      Leonardo Lima (KREV)
 * @github      https://github.com/leonardomalves
 *
 * @project     embarca-quadras
 * @file        components/customer/ReservationCountdown.tsx
 * @description Client reservation card with a countdown corrected by server_time. Calls onExpire once when a pending reservation runs out.
 *
 * Copyright (c) 2026 Leonardo Lima
 */

'use client';

import { useCallback, useEffect, useRef, useState } from 'react';

import type { Reservation } from '@/lib/types';
import { formatCountdown, formatHourRange, remainingMs } from '@/lib/time';

interface ReservationCountdownProps {
  reservation: Reservation;
  serverOffsetMs: number;
  onExpire: (reservationId: string) => void;
}

const STATUS_LABEL: Record<Reservation['status'], string> = {
  pending: 'Aguardando pagamento',
  confirmed: 'Confirmada',
  expired: 'Expirada',
  cancelled: 'Cancelada',
};

export function ReservationCountdown({ reservation, serverOffsetMs, onExpire }: ReservationCountdownProps) {
  const [now, setNow] = useState(() => Date.now());
  const isPending = reservation.status === 'pending';
  const expiredNotified = useRef(false);

  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);

  const remaining = remainingMs(reservation.expires_at, serverOffsetMs, now);
  const notifyExpire = useCallback(() => onExpire(reservation.id), [onExpire, reservation.id]);

  useEffect(() => {
    if (!isPending || remaining > 0 || expiredNotified.current) return;
    expiredNotified.current = true;
    notifyExpire();
  }, [isPending, remaining, notifyExpire]);

  return (
    <li className="reservation-card">
      <p className="reservation-title">
        {reservation.court_name}, {formatHourRange(reservation.hour)}
      </p>
      <p className="reservation-meta">
        <span className="reservation-name">{reservation.customer_name}</span> · {STATUS_LABEL[reservation.status]}
      </p>
      {isPending ? (
        <p className="reservation-timer">
          Tempo para pagar:{' '}
          <span role="timer" aria-label={`Restam ${formatCountdown(remaining)}`}>
            {formatCountdown(remaining)}
          </span>
        </p>
      ) : null}
    </li>
  );
}
