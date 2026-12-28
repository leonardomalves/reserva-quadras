/**
 * @author      Leonardo Lima (KREV)
 * @github      https://github.com/leonardomalves
 *
 * @project     embarca-quadras
 * @file        components/customer/CustomerBooking.tsx
 * @description Customer screen: tomorrow's grid, booking with name, active reservations with countdown, multiple-booking confirmation and slot_taken handling.
 *
 * Copyright (c) 2026 Leonardo Lima
 */

'use client';

import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';

import { Dialog } from '@/components/Dialog';
import { ApiError, createReservation, getMyReservations, getSlots } from '@/lib/api';
import type {
  CourtSlots,
  CreateReservationInput,
  MultipleConfirmationDetails,
  Reservation,
  SlotsResponse,
} from '@/lib/types';
import { computeServerOffset, formatCalendarDate, formatHourRange } from '@/lib/time';

import { ReservationCountdown } from './ReservationCountdown';
import { SlotGrid } from './SlotGrid';

const MAX_NAME_LENGTH = 80;
const SLOT_TAKEN_MESSAGE = 'Este horário acabou de ser reservado. A grade foi atualizada; escolha outro horário.';
const GENERIC_ERROR_MESSAGE = 'Algo inesperado aconteceu. Tente de novo.';

interface Notice {
  tone: 'success' | 'error' | 'info';
  text: string;
}

interface SelectedSlot {
  court: CourtSlots;
  hour: number;
}

interface PendingConfirmation {
  request: CreateReservationInput;
  courtName: string;
  hour: number;
  details: MultipleConfirmationDetails;
}

function messageFor(error: unknown): string {
  return error instanceof ApiError ? error.message : GENERIC_ERROR_MESSAGE;
}

/** Reads multiple_confirmation_required details defensively: only well-formed entries are kept. */
function parseMultipleDetails(details: Record<string, unknown>): MultipleConfirmationDetails {
  const reservations: MultipleConfirmationDetails['reservations'] = [];
  if (Array.isArray(details.reservations)) {
    for (const item of details.reservations) {
      if (typeof item !== 'object' || item === null) continue;
      const entry = item as Record<string, unknown>;
      if (typeof entry.court_name === 'string' && typeof entry.hour === 'number') {
        reservations.push({ court_name: entry.court_name, hour: entry.hour });
      }
    }
  }
  return { same_hour: details.same_hour === true, reservations };
}

export function CustomerBooking() {
  const [slots, setSlots] = useState<SlotsResponse | null>(null);
  const [slotsLoading, setSlotsLoading] = useState(true);
  const [slotsError, setSlotsError] = useState<string | null>(null);

  const [reservations, setReservations] = useState<Reservation[]>([]);
  const [myError, setMyError] = useState<string | null>(null);
  const [serverOffsetMs, setServerOffsetMs] = useState(0);

  const [selected, setSelected] = useState<SelectedSlot | null>(null);
  const [name, setName] = useState('');
  const [nameError, setNameError] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [pending, setPending] = useState<PendingConfirmation | null>(null);

  const [submitting, setSubmitting] = useState(false);
  const submittingRef = useRef(false);
  const [notice, setNotice] = useState<Notice | null>(null);

  const nameInputRef = useRef<HTMLInputElement>(null);

  const loadSlots = useCallback(async () => {
    setSlotsLoading(true);
    try {
      const data = await getSlots();
      setSlots(data);
      setSlotsError(null);
    } catch (error) {
      setSlotsError(messageFor(error));
    } finally {
      setSlotsLoading(false);
    }
  }, []);

  const loadMine = useCallback(async () => {
    try {
      const data = await getMyReservations();
      const serverTime = data.reservations[0]?.server_time;
      if (serverTime) setServerOffsetMs(computeServerOffset(serverTime));
      setReservations(data.reservations);
      setMyError(null);
    } catch (error) {
      setMyError(messageFor(error));
    }
  }, []);

  useEffect(() => {
    void loadSlots();
    void loadMine();
  }, [loadSlots, loadMine]);

  const handleExpire = useCallback(
    async (reservationId: string) => {
      try {
        // The staff may have confirmed it meanwhile, so the server decides what happened.
        let data = await getMyReservations();
        let current = data.reservations.find((reservation) => reservation.id === reservationId);
        for (let attempt = 0; current?.status === 'pending' && attempt < 5; attempt += 1) {
          await new Promise((resolve) => setTimeout(resolve, 1000));
          data = await getMyReservations();
          current = data.reservations.find((reservation) => reservation.id === reservationId);
        }
        setReservations(data.reservations);
        setMyError(null);
        setNotice(
          current?.status === 'confirmed'
            ? { tone: 'success', text: `Pagamento confirmado: ${current.court_name}, ${formatHourRange(current.hour)}.` }
            : { tone: 'info', text: 'O prazo da reserva terminou e o horário voltou a ficar livre.' },
        );
      } catch (error) {
        setMyError(messageFor(error));
      }
      void loadSlots();
    },
    [loadSlots],
  );

  function openBooking(court: CourtSlots, hour: number) {
    setSelected({ court, hour });
    setName('');
    setNameError(null);
    setFormError(null);
  }

  function closeBooking() {
    if (submittingRef.current) return;
    setSelected(null);
    setNameError(null);
    setFormError(null);
  }

  function closePending() {
    if (submittingRef.current) return;
    setPending(null);
    setFormError(null);
  }

  async function submitReservation(request: CreateReservationInput, courtName: string, hour: number) {
    if (submittingRef.current) return;
    submittingRef.current = true;
    setSubmitting(true);
    setFormError(null);

    try {
      const created = await createReservation(request);
      if (created.server_time) setServerOffsetMs(computeServerOffset(created.server_time));
      setReservations((current) => [created, ...current.filter((reservation) => reservation.id !== created.id)]);
      setSelected(null);
      setPending(null);
      setNameError(null);
      setNotice({
        tone: 'success',
        text: `Horário reservado: ${created.court_name}, ${formatHourRange(created.hour)}. Você tem 10 minutos para concluir o pagamento.`,
      });
      void loadSlots();
    } catch (error) {
      if (error instanceof ApiError) {
        switch (error.code) {
          case 'multiple_confirmation_required':
            setSelected(null);
            setPending({ request, courtName, hour, details: parseMultipleDetails(error.details) });
            break;
          case 'slot_taken':
            setSelected(null);
            setPending(null);
            setNotice({ tone: 'error', text: SLOT_TAKEN_MESSAGE });
            void loadSlots();
            break;
          case 'validation_error': {
            const fields = error.details.fields;
            const customerNameError =
              typeof fields === 'object' && fields !== null
                ? (fields as Record<string, unknown>).customer_name
                : undefined;
            if (typeof customerNameError === 'string') {
              setNameError(customerNameError);
            } else {
              setFormError(error.message);
            }
            break;
          }
          default:
            setFormError(error.message);
        }
      } else {
        setFormError(messageFor(error));
      }
    } finally {
      submittingRef.current = false;
      setSubmitting(false);
    }
  }

  function handleBookingSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected || !slots || submittingRef.current) return;

    const trimmed = name.trim();
    if (trimmed === '') {
      setNameError('Informe seu nome para reservar.');
      nameInputRef.current?.focus();
      return;
    }
    if (trimmed.length > MAX_NAME_LENGTH) {
      setNameError(`Use no máximo ${MAX_NAME_LENGTH} caracteres.`);
      nameInputRef.current?.focus();
      return;
    }

    setNameError(null);
    void submitReservation(
      {
        court_id: selected.court.id,
        date: slots.date,
        hour: selected.hour,
        customer_name: trimmed,
        confirm_multiple: false,
      },
      selected.court.name,
      selected.hour,
    );
  }

  function handleConfirmMultiple() {
    if (!pending) return;
    void submitReservation({ ...pending.request, confirm_multiple: true }, pending.courtName, pending.hour);
  }

  const dateLabel = slots ? formatCalendarDate(slots.date) : null;

  return (
    <main className="page">
      <header className="page-header">
        <h1>Reserva de quadras</h1>
        <p className="page-subtitle">{dateLabel ? `Horários de ${dateLabel}` : 'Horários de amanhã'}</p>
      </header>

      <div className="notice-region" role="status" aria-live="polite">
        {notice ? <p className={`notice notice--${notice.tone}`}>{notice.text}</p> : null}
      </div>

      <section className="panel" aria-labelledby="my-reservations-heading">
        <h2 id="my-reservations-heading">Minhas reservas</h2>
        {myError ? (
          <p className="error" role="alert">
            {myError}{' '}
            <button type="button" className="button secondary" onClick={() => void loadMine()}>
              Tentar de novo
            </button>
          </p>
        ) : null}
        {reservations.length === 0 ? (
          <p className="muted">Você não tem reservas ativas para amanhã.</p>
        ) : (
          <ul className="reservation-list" aria-labelledby="my-reservations-heading">
            {reservations.map((reservation) => (
              <ReservationCountdown
                key={reservation.id}
                reservation={reservation}
                serverOffsetMs={serverOffsetMs}
                onExpire={handleExpire}
              />
            ))}
          </ul>
        )}
      </section>

      <section className="panel" aria-labelledby="slots-heading">
        <h2 id="slots-heading">Escolha um horário</h2>
        <p className="muted">Livre: você pode reservar. Ocupado: o horário já tem reserva ativa.</p>
        {slotsError ? (
          <p className="error" role="alert">
            {slotsError}{' '}
            <button type="button" className="button secondary" onClick={() => void loadSlots()}>
              Tentar de novo
            </button>
          </p>
        ) : null}
        {slots ? (
          <SlotGrid courts={slots.courts} onSelect={openBooking} />
        ) : slotsLoading ? (
          <p className="muted" role="status">
            Carregando horários…
          </p>
        ) : null}
      </section>

      {selected && !pending && slots ? (
        <Dialog title="Reservar horário" onClose={closeBooking} initialFocusRef={nameInputRef}>
          <form className="form" onSubmit={handleBookingSubmit} noValidate>
            <p className="dialog-summary">
              {selected.court.name}, {formatHourRange(selected.hour)} · {formatCalendarDate(slots.date)}
            </p>
            <label htmlFor="customer-name" className="field-label">
              Seu nome
            </label>
            <input
              id="customer-name"
              ref={nameInputRef}
              className="text-input"
              type="text"
              autoComplete="name"
              value={name}
              onChange={(event) => setName(event.target.value)}
              aria-invalid={nameError !== null}
              aria-describedby={nameError ? 'customer-name-error' : undefined}
            />
            {nameError ? (
              <p id="customer-name-error" className="field-error" role="alert">
                {nameError}
              </p>
            ) : null}
            {formError ? (
              <p className="field-error" role="alert">
                {formError}
              </p>
            ) : null}
            <div className="dialog-actions">
              <button type="button" className="button secondary" onClick={closeBooking} disabled={submitting}>
                Cancelar
              </button>
              <button type="submit" className="button primary" disabled={submitting}>
                {submitting ? 'Reservando…' : 'Reservar'}
              </button>
            </div>
          </form>
        </Dialog>
      ) : null}

      {pending ? (
        <Dialog title="Você já tem reserva neste dia" onClose={closePending}>
          <div className="form">
            <p>Estas reservas já estão ativas para o dia:</p>
            <ul className="confirm-list">
              {pending.details.reservations.map((existing, index) => (
                <li key={`${existing.court_name}-${existing.hour}-${index}`}>
                  {existing.court_name}, {formatHourRange(existing.hour)}
                </li>
              ))}
            </ul>
            <p>
              Nova reserva: <strong>{pending.courtName}, {formatHourRange(pending.hour)}</strong>
            </p>
            {pending.details.same_hour ? (
              <p className="warning" role="note">
                Atenção: você já tem uma reserva neste mesmo horário.
              </p>
            ) : null}
            <p className="muted">Se você reservar também, as duas reservas ficam ativas.</p>
            {formError ? (
              <p className="field-error" role="alert">
                {formError}
              </p>
            ) : null}
            <div className="dialog-actions">
              <button type="button" className="button secondary" onClick={closePending} disabled={submitting}>
                Cancelar
              </button>
              <button type="button" className="button primary" onClick={handleConfirmMultiple} disabled={submitting}>
                {submitting ? 'Reservando…' : 'Reservar também'}
              </button>
            </div>
          </div>
        </Dialog>
      ) : null}
    </main>
  );
}
