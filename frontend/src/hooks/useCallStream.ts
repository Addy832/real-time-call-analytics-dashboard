// EventSource wrapper for /api/stream (CLAUDE.md §8). On each `call` event it:
//   1. prepends the call to the live-feed cache in place (instant feedback), and
//   2. triggers a DEBOUNCED refresh of the aggregate metrics (summary/volume/
//      conversion) so a burst of calls causes one refetch, not one per call.
//
// EventSource is used (not fetch) because it reconnects automatically on drop.

import { useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';

import { apiUrl } from '../api/client';
import { useRefreshMetrics } from '../api/queries';
import type { Call, CallPage, Filters } from '../api/types';

const FEED_CAP = 100; // keep the in-memory feed bounded
const REFRESH_DEBOUNCE_MS = 800;

/** Does a streamed call match the active filters? Mirrors backend filtering so
 *  the feed doesn't show calls the current view has filtered out. */
function matchesFilters(call: Call, filters: Filters): boolean {
  if (filters.campaign_id !== undefined && call.campaign_id !== filters.campaign_id) return false;
  if (filters.call_status && call.display_status !== filters.call_status) return false;
  // We intentionally don't re-check the date window: a live call is "now", which
  // is inside any window ending at now (the default). Custom end dates in the
  // past simply won't receive live prepends, which is the correct behaviour.
  return true;
}

export function useCallStream(filters: Filters) {
  const qc = useQueryClient();
  const refreshMetrics = useRefreshMetrics();
  const [connected, setConnected] = useState(false);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    const source = new EventSource(apiUrl('/api/stream'));

    source.onopen = () => setConnected(true);
    source.onerror = () => setConnected(false); // EventSource auto-reconnects

    source.addEventListener('call', (event) => {
      const call = JSON.parse((event as MessageEvent).data) as Call;
      if (!matchesFilters(call, filters)) return;

      // Prepend into the feed cache for the current filter key, de-duping by id.
      qc.setQueryData<CallPage>(['calls', filters], (prev) => {
        if (!prev) return prev;
        if (prev.items.some((c) => c.id === call.id)) return prev;
        return { ...prev, items: [call, ...prev.items].slice(0, FEED_CAP) };
      });

      // Debounced metrics refresh.
      if (debounceRef.current) clearTimeout(debounceRef.current);
      debounceRef.current = setTimeout(refreshMetrics, REFRESH_DEBOUNCE_MS);
    });

    return () => {
      source.close();
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
    // Re-subscribe when filters change so prepends target the right cache key.
  }, [qc, refreshMetrics, filters]);

  return { connected };
}
