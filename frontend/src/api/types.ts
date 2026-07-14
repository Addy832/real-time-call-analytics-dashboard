// Mirrors the backend contract (CLAUDE.md §5/§6). Enums are TS unions, never
// bare strings, so the compiler catches a typo'd status at build time.

export type Source = 'GOOGLE_ADS' | 'FACEBOOK' | 'ORGANIC' | 'DIRECT';
export type CallStatus = 'CONNECTED' | 'MISSED';
export type CallOutcome = 'CONVERTED' | 'NOT_CONVERTED';

// The collapsed display status the feed and filters use (CLAUDE.md §4.1).
export type DisplayStatus = 'connected' | 'missed' | 'converted';

export interface Campaign {
  id: number;
  name: string;
  source: Source;
}

export interface Call {
  id: number;
  campaign_id: number;
  caller_number: string;
  status: CallStatus;
  outcome: CallOutcome;
  started_at: string; // ISO 8601 UTC
  duration_sec: number;
  created_at: string;
  campaign_name: string | null;
  source: string | null;
  display_status: DisplayStatus;
}

export interface CallPage {
  items: Call[];
  next_cursor: number | null;
}

export type Granularity = 'hourly' | 'daily';

export interface VolumeBucket {
  bucket: string;
  total: number;
  connected: number;
  missed: number;
  converted: number;
}

export type GroupBy = 'source' | 'campaign';

export interface ConversionRow {
  key: string;
  total_calls: number;
  conversions: number;
  conversion_rate: number;
}

export interface SummaryWindow {
  total_calls: number;
  connected: number;
  missed: number;
  conversions: number;
  conversion_rate: number;
  missed_rate: number;
}

export interface SummaryChange {
  total_calls_pct: number | null;
  conversions_pct: number | null;
  conversion_rate_delta: number;
  missed_rate_delta: number;
}

export interface Summary {
  current: SummaryWindow;
  previous: SummaryWindow;
  change: SummaryChange;
}

// Shared filter state (CLAUDE.md §6). Dates are ISO strings or undefined (= default window).
export interface Filters {
  start?: string;
  end?: string;
  campaign_id?: number;
  call_status?: DisplayStatus;
}
