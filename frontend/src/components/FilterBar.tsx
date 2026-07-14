// Date range + campaign + display-status filters. Presentational: it reads the
// current filters and reports changes up via patchFilters (URL-synced).

import { useCampaigns } from '../api/queries';
import type { DisplayStatus, Filters } from '../api/types';
import DateRangePicker from './DateRangePicker';

interface Props {
  filters: Filters;
  patchFilters: (patch: Partial<Filters>) => void;
  onReset: () => void;
}

const STATUS_OPTIONS: { value: DisplayStatus; label: string }[] = [
  { value: 'converted', label: 'Converted' },
  { value: 'connected', label: 'Connected' },
  { value: 'missed', label: 'Missed' },
];

export default function FilterBar({ filters, patchFilters, onReset }: Props) {
  const { data: campaigns } = useCampaigns();

  return (
    <div className="filter-bar">
      {/* One calendar in range mode replaces the two date inputs; future days
          are disabled inside the picker. */}
      <DateRangePicker filters={filters} patchFilters={patchFilters} />

      <label className="field">
        Campaign
        <select
          value={filters.campaign_id ?? ''}
          onChange={(e) =>
            patchFilters({
              campaign_id: e.target.value ? Number(e.target.value) : undefined,
            })
          }
        >
          <option value="">All campaigns</option>
          {campaigns?.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
      </label>

      <label className="field">
        Status
        <select
          value={filters.call_status ?? ''}
          onChange={(e) =>
            patchFilters({
              call_status: e.target.value ? (e.target.value as DisplayStatus) : undefined,
            })
          }
        >
          <option value="">All statuses</option>
          {STATUS_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </select>
      </label>

      <button className="reset-btn" onClick={onReset}>
        Reset to last 7 days
      </button>
    </div>
  );
}
