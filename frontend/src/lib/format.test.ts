import { describe, expect, it } from 'vitest';

import {
  DISPLAY_STATUS_META,
  formatDuration,
  formatPct,
  formatSignedPct,
  formatSignedPoints,
} from './format';

describe('format helpers', () => {
  it('formats percentages', () => {
    expect(formatPct(0.2475)).toBe('24.8%');
    expect(formatPct(0, 0)).toBe('0%');
  });

  it('formats signed period-over-period pct, with — for no baseline', () => {
    expect(formatSignedPct(0.18)).toBe('+18%');
    expect(formatSignedPct(-0.05)).toBe('-5%');
    expect(formatSignedPct(null)).toBe('—');
  });

  it('formats rate deltas as signed points', () => {
    expect(formatSignedPoints(0.03)).toBe('+3.0pp');
    expect(formatSignedPoints(-0.012)).toBe('-1.2pp');
  });

  it('formats duration, with — for zero (missed calls)', () => {
    expect(formatDuration(0)).toBe('—');
    expect(formatDuration(45)).toBe('45s');
    expect(formatDuration(125)).toBe('2m 5s');
  });

  it('maps every display status to a label and colour', () => {
    expect(DISPLAY_STATUS_META.missed.label).toBe('Missed');
    expect(DISPLAY_STATUS_META.converted.color).toMatch(/^#/);
    expect(DISPLAY_STATUS_META.connected.color).toMatch(/^#/);
  });
});
