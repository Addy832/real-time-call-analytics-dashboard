// Single range calendar (replaces the two date inputs). A trigger button shows
// the current range and opens a popover with one calendar in range mode — click
// a start day then an end day. Future days are disabled: there's no future data
// (only completed calls exist, CLAUDE.md §4.4), so this is the calendar-native
// version of the old `max` guard.

import { useEffect, useRef, useState } from 'react';
import { DayPicker, type DateRange } from 'react-day-picker';
import 'react-day-picker/style.css';

import type { Filters } from '../api/types';

interface Props {
  filters: Filters;
  patchFilters: (patch: Partial<Filters>) => void;
}

// Parse a naive local ISO string ("2026-07-06T00:00:00") to a local Date at
// midnight. Avoids the UTC shift `new Date(iso)` introduces for date-only values.
function parseLocalDate(iso?: string): Date | undefined {
  if (!iso) return undefined;
  const parts = iso.slice(0, 10).split('-');
  const y = Number(parts[0]);
  const m = Number(parts[1]);
  const d = Number(parts[2]);
  if (Number.isNaN(y) || Number.isNaN(m) || Number.isNaN(d)) return undefined;
  return new Date(y, m - 1, d);
}

// Local YYYY-MM-DD (not toISOString, which would convert to UTC and can roll the
// day over in the evening).
function formatISODate(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(
    d.getDate(),
  ).padStart(2, '0')}`;
}

const DISPLAY_OPTS: Intl.DateTimeFormatOptions = {
  month: 'short',
  day: 'numeric',
  year: 'numeric',
};

function formatRangeLabel(range: DateRange | undefined): string {
  if (!range?.from) return 'Select dates';
  const from = range.from.toLocaleDateString(undefined, DISPLAY_OPTS);
  if (!range.to) return `${from} – …`;
  return `${from} – ${range.to.toLocaleDateString(undefined, DISPLAY_OPTS)}`;
}

export default function DateRangePicker({ filters, patchFilters }: Props) {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  const selected: DateRange | undefined =
    filters.start || filters.end
      ? { from: parseLocalDate(filters.start), to: parseLocalDate(filters.end) }
      : undefined;

  // Close on outside click / Escape.
  useEffect(() => {
    if (!open) return;
    function onPointerDown(e: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') setOpen(false);
    }
    document.addEventListener('mousedown', onPointerDown);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onPointerDown);
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);

  function handleSelect(range: DateRange | undefined) {
    // Start-of-day for `from`, end-of-day for `to` — same wire format the two
    // inputs produced, so the rest of the app is unchanged.
    patchFilters({
      start: range?.from ? `${formatISODate(range.from)}T00:00:00` : undefined,
      end: range?.to ? `${formatISODate(range.to)}T23:59:59` : undefined,
    });
  }

  return (
    <div className="field date-range" ref={containerRef}>
      Date range
      <button
        type="button"
        className="date-range-trigger"
        aria-haspopup="dialog"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
      >
        {formatRangeLabel(selected)}
      </button>
      {open && (
        <div className="date-range-popover" role="dialog" aria-label="Select date range">
          <DayPicker
            mode="range"
            selected={selected}
            onSelect={handleSelect}
            defaultMonth={selected?.from ?? new Date()}
            // No future data → future days aren't selectable.
            disabled={{ after: new Date() }}
            numberOfMonths={1}
            showOutsideDays
          />
        </div>
      )}
    </div>
  );
}
