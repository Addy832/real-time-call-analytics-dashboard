// Call volume over time, stacked by display status, with an hourly/daily toggle.
// The <BarChart> is driven purely by the `data` array (presentational, §11); the
// surrounding widget owns the toggle + data fetch and handles loading/empty/error.

import { useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

import { useVolume } from '../api/queries';
import type { Filters, Granularity } from '../api/types';
import { DISPLAY_STATUS_META, formatDateLabel } from '../lib/format';
import QueryState from './QueryState';

interface Props {
  filters: Filters;
}

export default function VolumeChart({ filters }: Props) {
  const [granularity, setGranularity] = useState<Granularity>('daily');
  const { data, isLoading, isError, error } = useVolume(filters, granularity);

  const chartData =
    data?.map((b) => ({
      bucket: formatDateLabel(b.bucket),
      Missed: b.missed,
      Connected: b.connected,
      Converted: b.converted,
    })) ?? [];

  return (
    <div className="card">
      <div className="card-head">
        <h2>Call volume</h2>
        <div className="toggle">
          {(['daily', 'hourly'] as Granularity[]).map((g) => (
            <button
              key={g}
              className={granularity === g ? 'active' : ''}
              onClick={() => setGranularity(g)}
            >
              {g === 'daily' ? 'Daily' : 'Hourly'}
            </button>
          ))}
        </div>
      </div>
      <QueryState
        isLoading={isLoading}
        isError={isError}
        error={error}
        isEmpty={chartData.length === 0}
      >
        <ResponsiveContainer width="100%" height={260}>
          <BarChart data={chartData} margin={{ top: 8, right: 8, bottom: 0, left: -18 }}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#eef0f3" />
            <XAxis dataKey="bucket" fontSize={12} tickLine={false} />
            <YAxis fontSize={12} tickLine={false} allowDecimals={false} />
            <Tooltip />
            <Legend wrapperStyle={{ fontSize: 12 }} />
            {/* Stacked in the same order as the display trichotomy. */}
            <Bar dataKey="Missed" stackId="v" fill={DISPLAY_STATUS_META.missed.color} />
            <Bar dataKey="Connected" stackId="v" fill={DISPLAY_STATUS_META.connected.color} />
            <Bar dataKey="Converted" stackId="v" fill={DISPLAY_STATUS_META.converted.color} />
          </BarChart>
        </ResponsiveContainer>
      </QueryState>
    </div>
  );
}
