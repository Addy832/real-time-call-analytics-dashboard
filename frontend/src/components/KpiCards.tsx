// Top-line KPIs with previous-period deltas (CLAUDE.md §4.6). Delta colour
// encodes good/bad per metric: more calls/conversions is good; a higher missed
// rate is bad (so an upward missed-rate delta is red).

import { useSummary } from '../api/queries';
import type { Filters } from '../api/types';
import { formatNumber, formatPct, formatSignedPct, formatSignedPoints } from '../lib/format';
import QueryState from './QueryState';

interface Props {
  filters: Filters;
}

interface CardProps {
  label: string;
  value: string;
  deltaText: string;
  deltaSign: number; // -1 / 0 / +1 direction of the raw change
  higherIsBetter: boolean;
}

function KpiCard({ label, value, deltaText, deltaSign, higherIsBetter }: CardProps) {
  // Map raw direction → good/bad → colour class.
  let cls = 'flat';
  if (deltaSign !== 0) {
    const isGood = higherIsBetter ? deltaSign > 0 : deltaSign < 0;
    cls = isGood ? 'up' : 'down';
  }
  return (
    <div className="kpi-card">
      <div className="label">{label}</div>
      <div className="value">{value}</div>
      <div className={`delta ${cls}`}>{deltaText} vs prev. period</div>
    </div>
  );
}

export default function KpiCards({ filters }: Props) {
  const { data, isLoading, isError, error } = useSummary(filters);

  return (
    <QueryState isLoading={isLoading} isError={isError} error={error}>
      {data && (
        <div className="kpi-row">
          <KpiCard
            label="Total calls"
            value={formatNumber(data.current.total_calls)}
            deltaText={formatSignedPct(data.change.total_calls_pct)}
            deltaSign={data.change.total_calls_pct ?? 0}
            higherIsBetter
          />
          <KpiCard
            label="Conversions"
            value={formatNumber(data.current.conversions)}
            deltaText={formatSignedPct(data.change.conversions_pct)}
            deltaSign={data.change.conversions_pct ?? 0}
            higherIsBetter
          />
          <KpiCard
            label="Conversion rate"
            value={formatPct(data.current.conversion_rate)}
            deltaText={formatSignedPoints(data.change.conversion_rate_delta)}
            deltaSign={data.change.conversion_rate_delta}
            higherIsBetter
          />
          <KpiCard
            label="Missed rate"
            value={formatPct(data.current.missed_rate)}
            deltaText={formatSignedPoints(data.change.missed_rate_delta)}
            deltaSign={data.change.missed_rate_delta}
            higherIsBetter={false}
          />
        </div>
      )}
    </QueryState>
  );
}
