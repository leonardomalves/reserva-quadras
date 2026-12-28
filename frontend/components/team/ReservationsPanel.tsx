/**
 * @author      Leonardo Lima (KREV)
 * @github      https://github.com/leonardomalves
 *
 * @project     embarca-quadras
 * @file        components/team/ReservationsPanel.tsx
 * @description Team reservations table: confirm payment for both roles, cancel only for admins.
 *
 * Copyright (c) 2026 Leonardo Lima
 */

'use client';

import { useCallback, useEffect, useRef, useState } from 'react';

import { Dialog } from '@/components/Dialog';
import { cancelReservation, confirmReservation, getSlots, listReservations } from '@/lib/api';
import type { Reservation, ReservationStatus } from '@/lib/types';
import { formatCalendarDate, formatHourRange, formatStartHour } from '@/lib/time';

const STATUS_LABEL: Record<ReservationStatus, string> = {
  pending: 'Aguardando pagamento',
  confirmed: 'Confirmada',
  expired: 'Expirada',
  cancelled: 'Cancelada',
};

interface ReservationsPanelProps {
  token: string;
  isAdmin: boolean;
  /** Returns the message to show, or an empty string when the session was closed. */
  reportError: (error: unknown) => string;
}

export function ReservationsPanel({ token, isAdmin, reportError }: ReservationsPanelProps) {
  const [date, setDate] = useState<string | null>(null);
  const [items, setItems] = useState<Reservation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [cancelTarget, setCancelTarget] = useState<Reservation | null>(null);
  const busyRef = useRef(false);

  const load = useCallback(
    async (day: string | undefined) => {
      setLoading(true);
      try {
        const data = await listReservations(token, day);
        setItems(data.reservations);
        setError(null);
      } catch (err) {
        setError(reportError(err));
      } finally {
        setLoading(false);
      }
    },
    [token, reportError],
  );

  useEffect(() => {
    let active = true;
    getSlots()
      .then((data) => {
        if (active) setDate(data.date);
      })
      .catch(() => {
        // Without the date the API uses its default (tomorrow).
        if (active) setDate('');
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (date === null) return;
    void load(date || undefined);
  }, [date, load]);

  async function runAction(reservationId: string, action: () => Promise<Reservation>, success: (r: Reservation) => string) {
    if (busyRef.current) return;
    busyRef.current = true;
    setBusyId(reservationId);
    setNotice(null);
    setError(null);
    try {
      const updated = await action();
      setItems((current) => current.map((item) => (item.id === updated.id ? updated : item)));
      setNotice(success(updated));
    } catch (err) {
      const message = reportError(err);
      if (message) {
        setError(message);
        void load(date || undefined);
      }
    } finally {
      busyRef.current = false;
      setBusyId(null);
    }
  }

  function handleConfirm(reservation: Reservation) {
    void runAction(
      reservation.id,
      () => confirmReservation(token, reservation.id),
      (updated) => `Pagamento confirmado: ${updated.customer_name}, ${updated.court_name} às ${formatStartHour(updated.hour)}.`,
    );
  }

  function handleCancelConfirmed(reservation: Reservation) {
    setCancelTarget(null);
    void runAction(
      reservation.id,
      () => cancelReservation(token, reservation.id),
      (updated) => `Reserva cancelada: ${updated.customer_name}, ${updated.court_name} às ${formatStartHour(updated.hour)}.`,
    );
  }

  const dateLabel = date ? formatCalendarDate(date) : null;

  return (
    <section className="panel" aria-labelledby="reservations-heading">
      <div className="panel-heading">
        <h2 id="reservations-heading">Reservas</h2>
        <label className="date-filter">
          <span className="field-label">Data</span>
          <input
            type="date"
            className="text-input"
            value={date ?? ''}
            onChange={(event) => setDate(event.target.value)}
          />
        </label>
      </div>
      {dateLabel ? <p className="muted">{dateLabel}</p> : null}

      <div className="notice-region" role="status" aria-live="polite">
        {notice ? <p className="notice notice--success">{notice}</p> : null}
      </div>
      {error ? (
        <p className="field-error" role="alert">
          {error}{' '}
          <button type="button" className="button secondary" onClick={() => void load(date || undefined)}>
            Tentar de novo
          </button>
        </p>
      ) : null}

      {loading && items.length === 0 ? (
        <p className="muted" role="status">
          Carregando reservas…
        </p>
      ) : items.length === 0 ? (
        <p className="muted">Nenhuma reserva para esta data.</p>
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">Quadra</th>
                <th scope="col">Horário</th>
                <th scope="col">Cliente</th>
                <th scope="col">Situação</th>
                <th scope="col">Ações</th>
              </tr>
            </thead>
            <tbody>
              {items.map((reservation) => {
                const isBusy = busyId === reservation.id;
                const isActive = reservation.status === 'pending' || reservation.status === 'confirmed';
                return (
                  <tr key={reservation.id}>
                    <td>{reservation.court_name}</td>
                    <td>{formatHourRange(reservation.hour)}</td>
                    <td>{reservation.customer_name}</td>
                    <td>{STATUS_LABEL[reservation.status]}</td>
                    <td>
                      <div className="row-actions">
                        {reservation.status === 'pending' ? (
                          <button
                            type="button"
                            className="button primary small"
                            disabled={isBusy}
                            aria-label={`Confirmar pagamento de ${reservation.customer_name}`}
                            onClick={() => handleConfirm(reservation)}
                          >
                            Confirmar pagamento
                          </button>
                        ) : null}
                        {isAdmin && isActive ? (
                          <button
                            type="button"
                            className="button danger small"
                            disabled={isBusy}
                            aria-label={`Cancelar reserva de ${reservation.customer_name}`}
                            onClick={() => setCancelTarget(reservation)}
                          >
                            Cancelar reserva
                          </button>
                        ) : null}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {cancelTarget ? (
        <Dialog title="Cancelar reserva" onClose={() => setCancelTarget(null)}>
          <div className="form">
            <p>
              Cancelar a reserva de <strong>{cancelTarget.customer_name}</strong>, {cancelTarget.court_name} às{' '}
              {formatStartHour(cancelTarget.hour)}? O horário volta a ficar livre.
            </p>
            <div className="dialog-actions">
              <button type="button" className="button secondary" onClick={() => setCancelTarget(null)}>
                Voltar
              </button>
              <button type="button" className="button danger" onClick={() => handleCancelConfirmed(cancelTarget)}>
                Cancelar reserva
              </button>
            </div>
          </div>
        </Dialog>
      ) : null}
    </section>
  );
}
