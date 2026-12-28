/**
 * @author      Leonardo Lima (KREV)
 * @github      https://github.com/leonardomalves
 *
 * @project     embarca-quadras
 * @file        components/customer/SlotGrid.tsx
 * @description Grid of the 14 hourly slots per court. Free and occupied slots differ by text, not only by colour.
 *
 * Copyright (c) 2026 Leonardo Lima
 */

'use client';

import type { CourtSlots } from '@/lib/types';
import { formatHourRange } from '@/lib/time';

interface SlotGridProps {
  courts: CourtSlots[];
  onSelect: (court: CourtSlots, hour: number) => void;
}

export function SlotGrid({ courts, onSelect }: SlotGridProps) {
  return (
    <div className="court-list">
      {courts.map((court) => (
        <fieldset key={court.id} className="court">
          <legend className="court-name">{court.name}</legend>
          <ul className="slot-grid">
            {court.slots.map((slot) => {
              const range = formatHourRange(slot.hour);
              if (!slot.available) {
                return (
                  <li key={slot.hour}>
                    <button
                      type="button"
                      className="slot slot--taken"
                      disabled
                      aria-label={`${court.name}, ${range}: ocupado`}
                    >
                      <span className="slot-hour">{range}</span>
                      <span className="slot-status">Ocupado</span>
                    </button>
                  </li>
                );
              }
              return (
                <li key={slot.hour}>
                  <button
                    type="button"
                    className="slot slot--free"
                    aria-label={`${court.name}, ${range}: livre, reservar`}
                    onClick={() => onSelect(court, slot.hour)}
                  >
                    <span className="slot-hour">{range}</span>
                    <span className="slot-status">Livre</span>
                  </button>
                </li>
              );
            })}
          </ul>
        </fieldset>
      ))}
    </div>
  );
}
