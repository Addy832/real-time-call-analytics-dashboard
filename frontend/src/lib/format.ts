// Presentation helpers: number/date/pct formatting and the display-status
// mapping. The mapping lives ONCE here (CLAUDE.md §11); charts and the feed
// consume it rather than re-deriving colours/labels.

import type { DisplayStatus } from '../api/types';

export function formatPct(value: number, digits = 1): string {
  return `${(value * 100).toFixed(digits)}%`;
}

/** Signed percentage for previous-period deltas. null → "—" (no baseline). */
export function formatSignedPct(value: number | null, digits = 0): string {
  if (value === null) return '—';
  const sign = value > 0 ? '+' : '';
  return `${sign}${(value * 100).toFixed(digits)}%`;
}

/** Signed absolute point delta for rate comparisons (e.g. +2.4pp). */
export function formatSignedPoints(value: number, digits = 1): string {
  const sign = value > 0 ? '+' : '';
  return `${sign}${(value * 100).toFixed(digits)}pp`;
}

export function formatNumber(value: number): string {
  return value.toLocaleString();
}

/** UTC ISO → local time-of-day for the live feed. */
export function formatTime(iso: string): string {
  return new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

/** UTC ISO → local short date (used for daily volume axis labels). */
export function formatDateLabel(bucket: string): string {
  // Daily buckets are "YYYY-MM-DD"; hourly are "YYYY-MM-DDTHH:00".
  const isHourly = bucket.includes('T');
  const d = new Date(isHourly ? `${bucket}:00Z` : `${bucket}T00:00:00Z`);
  return isHourly
    ? d.toLocaleTimeString([], { hour: '2-digit' })
    : d.toLocaleDateString([], { month: 'short', day: 'numeric' });
}

export function formatDuration(sec: number): string {
  if (sec <= 0) return '—';
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return m > 0 ? `${m}m ${s}s` : `${s}s`;
}

// Display-status presentation. Missed uses an attention colour because surfacing
// missed calls for follow-up is a core job of this dashboard (CLAUDE.md §11).
export const DISPLAY_STATUS_META: Record<DisplayStatus, { label: string; color: string }> = {
  converted: { label: 'Converted', color: '#16a34a' }, // green
  connected: { label: 'Connected', color: '#2563eb' }, // blue
  missed: { label: 'Missed', color: '#dc2626' }, // red — attention
};

export function displayStatusColor(status: DisplayStatus): string {
  return DISPLAY_STATUS_META[status].color;
}
