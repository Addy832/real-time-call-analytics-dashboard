// Filter state synced to URL search params so a filtered view is shareable and
// survives refresh (CLAUDE.md §11). The URL is the source of truth; a version
// counter forces a re-read after we mutate it.

import { useCallback, useMemo, useState } from 'react';

import type { DisplayStatus, Filters } from '../api/types';

function readFilters(): Filters {
  const p = new URLSearchParams(window.location.search);
  const filters: Filters = {};
  const start = p.get('start');
  const end = p.get('end');
  const campaignId = p.get('campaign_id');
  const status = p.get('call_status');
  if (start) filters.start = start;
  if (end) filters.end = end;
  if (campaignId) filters.campaign_id = Number(campaignId);
  if (status) filters.call_status = status as DisplayStatus;
  return filters;
}

function writeFilters(next: Filters): void {
  const p = new URLSearchParams();
  if (next.start) p.set('start', next.start);
  if (next.end) p.set('end', next.end);
  if (next.campaign_id !== undefined) p.set('campaign_id', String(next.campaign_id));
  if (next.call_status) p.set('call_status', next.call_status);
  const qs = p.toString();
  window.history.replaceState(null, '', qs ? `?${qs}` : window.location.pathname);
}

export function useFilters() {
  const [version, setVersion] = useState(0);

  // Re-read whenever we bump the version (after a URL write).
  const filters = useMemo(readFilters, [version]);

  const setFilters = useCallback((next: Filters) => {
    writeFilters(next);
    setVersion((v) => v + 1);
  }, []);

  const patchFilters = useCallback(
    (patch: Partial<Filters>) => {
      const merged: Filters = { ...readFilters(), ...patch };
      // An explicit `undefined` in the patch means "clear this filter".
      (Object.keys(patch) as (keyof Filters)[]).forEach((k) => {
        if (patch[k] === undefined) delete merged[k];
      });
      setFilters(merged);
    },
    [setFilters],
  );

  return { filters, setFilters, patchFilters };
}
