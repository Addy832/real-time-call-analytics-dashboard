// Thin fetch wrapper. All server reads go through here (and the query hooks that
// use it) — never fetch() inside a component (CLAUDE.md §11).

import type { Filters } from './types';

const BASE_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';

export function apiUrl(path: string): string {
  return `${BASE_URL}${path}`;
}

/** Serialize shared filters into query params, omitting undefined values. */
export function filtersToParams(filters: Filters): URLSearchParams {
  const params = new URLSearchParams();
  if (filters.start) params.set('start', filters.start);
  if (filters.end) params.set('end', filters.end);
  if (filters.campaign_id !== undefined) params.set('campaign_id', String(filters.campaign_id));
  if (filters.call_status) params.set('call_status', filters.call_status);
  return params;
}

/** GET JSON with a consistent error shape ({ detail }) surfaced as an Error. */
export async function getJson<T>(path: string, params?: URLSearchParams): Promise<T> {
  const qs = params && [...params.keys()].length ? `?${params.toString()}` : '';
  const res = await fetch(apiUrl(`${path}${qs}`));
  if (!res.ok) {
    // Backend errors are { detail: string }; fall back to status text otherwise.
    let detail = res.statusText;
    try {
      const body = (await res.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // non-JSON error body — keep statusText
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}
