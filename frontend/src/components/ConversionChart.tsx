// Conversion performance grouped by source or campaign (CLAUDE.md §4.3). Shows a
// horizontal bar of conversion rate per group, labelled with total calls so the
// manager sees both "how well it converts" and "how much volume it drives".
// This is the chart the dashboard exists to support (§1).

import { useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  LabelList,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

import { useConversion } from '../api/queries';
import type { Filters, GroupBy } from '../api/types';
import { DISPLAY_STATUS_META, formatPct } from '../lib/format';
import QueryState from './QueryState';

interface Props {
  filters: Filters;
}

export default function ConversionChart({ filters }: Props) {
  const [groupBy, setGroupBy] = useState<GroupBy>('campaign');
  const { data, isLoading, isError, error } = useConversion(filters, groupBy);

  // Rate as a percentage number for the axis; keep totals for the tooltip/label.
  const chartData =
    data?.map((row) => ({
      key: row.key,
      rate: Number((row.conversion_rate * 100).toFixed(1)),
      total_calls: row.total_calls,
      conversions: row.conversions,
    })) ?? [];

  const height = Math.max(200, chartData.length * 38 + 30);

  return (
    <div className="card">
      <div className="card-head">
        <h2>Conversion rate</h2>
        <div className="toggle">
          {(['campaign', 'source'] as GroupBy[]).map((g) => (
            <button key={g} className={groupBy === g ? 'active' : ''} onClick={() => setGroupBy(g)}>
              {g === 'campaign' ? 'By campaign' : 'By source'}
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
        <ResponsiveContainer width="100%" height={height}>
          <BarChart
            layout="vertical"
            data={chartData}
            margin={{ top: 4, right: 44, bottom: 0, left: 8 }}
          >
            <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#eef0f3" />
            <XAxis type="number" unit="%" fontSize={12} tickLine={false} />
            <YAxis
              type="category"
              dataKey="key"
              width={140}
              fontSize={12}
              tickLine={false}
              axisLine={false}
            />
            <Tooltip
              formatter={(value: number, _name, item) => [
                `${value}%  (${item.payload.conversions}/${item.payload.total_calls} calls)`,
                'Conversion rate',
              ]}
            />
            <Bar dataKey="rate" radius={[0, 4, 4, 0]}>
              {chartData.map((row) => (
                <Cell key={row.key} fill={DISPLAY_STATUS_META.converted.color} />
              ))}
              <LabelList
                dataKey="rate"
                position="right"
                formatter={(v: number) => formatPct(v / 100, 0)}
                fontSize={12}
              />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </QueryState>
    </div>
  );
}
