// TanStack Query hooks — the single place server reads happen. Components call
// these; they never touch fetch directly (CLAUDE.md §11). Query keys include the
// filters so changing a filter refetches, and SSE can target keys for refresh.

import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useCallback } from 'react';

import type {
  Campaign,
  CallPage,
  ConversionRow,
  Filters,
  GroupBy,
  Granularity,
  Summary,
  VolumeBucket,
} from './types';
import { filtersToParams, getJson } from './client';

export const queryKeys = {
  campaigns: ['campaigns'] as const,
  calls: (f: Filters) => ['calls', f] as const,
  volume: (f: Filters, g: Granularity) => ['volume', f, g] as const,
  conversion: (f: Filters, g: GroupBy) => ['conversion', f, g] as const,
  summary: (f: Filters) => ['summary', f] as const,
};

export function useCampaigns() {
  return useQuery({
    queryKey: queryKeys.campaigns,
    queryFn: () => getJson<Campaign[]>('/api/campaigns'),
    staleTime: 5 * 60 * 1000, // campaigns rarely change
  });
}

export function useCalls(filters: Filters) {
  return useQuery({
    queryKey: queryKeys.calls(filters),
    queryFn: () => getJson<CallPage>('/api/calls', filtersToParams(filters)),
  });
}

export function useVolume(filters: Filters, granularity: Granularity) {
  return useQuery({
    queryKey: queryKeys.volume(filters, granularity),
    queryFn: () => {
      const params = filtersToParams(filters);
      params.set('granularity', granularity);
      return getJson<VolumeBucket[]>('/api/metrics/volume', params);
    },
  });
}

export function useConversion(filters: Filters, groupBy: GroupBy) {
  return useQuery({
    queryKey: queryKeys.conversion(filters, groupBy),
    queryFn: () => {
      const params = filtersToParams(filters);
      params.set('group_by', groupBy);
      return getJson<ConversionRow[]>('/api/metrics/conversion', params);
    },
  });
}

export function useSummary(filters: Filters) {
  return useQuery({
    queryKey: queryKeys.summary(filters),
    queryFn: () => getJson<Summary>('/api/metrics/summary', filtersToParams(filters)),
  });
}

/**
 * Invalidate the aggregate queries (summary/volume/conversion) so they refetch.
 * Called debounced when new calls stream in — the metrics recompute, while the
 * live feed itself is updated in place (no refetch) for instant feedback.
 */
export function useRefreshMetrics() {
  const qc = useQueryClient();
  return useCallback(() => {
    qc.invalidateQueries({ queryKey: ['summary'] });
    qc.invalidateQueries({ queryKey: ['volume'] });
    qc.invalidateQueries({ queryKey: ['conversion'] });
  }, [qc]);
}
