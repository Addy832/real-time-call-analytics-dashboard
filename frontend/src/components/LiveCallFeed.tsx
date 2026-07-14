// Streaming list of recent calls, colour-coded by display status (missed uses
// the attention colour — surfacing missed calls is a core job, §11). Initial
// page comes from useCalls; useCallStream (run in Dashboard) prepends live calls
// into this same query cache, so this component just renders the cache.
//
// New <li> elements animate on mount via the `flash` class — existing items are
// keyed by id and don't remount, so they don't re-animate.

import { useCalls } from '../api/queries';
import type { Call, Filters } from '../api/types';
import { DISPLAY_STATUS_META, formatDuration, formatTime } from '../lib/format';
import QueryState from './QueryState';

interface Props {
  filters: Filters;
}

function CallRow({ call }: { call: Call }) {
  const meta = DISPLAY_STATUS_META[call.display_status];
  return (
    <li className="flash">
      <span className="status-bar" style={{ background: meta.color }} />
      <div>
        <div className="name">{call.campaign_name ?? 'Unknown campaign'}</div>
        <div className="meta">
          {call.caller_number} · {call.source} · {formatDuration(call.duration_sec)}
        </div>
      </div>
      <div style={{ textAlign: 'right' }}>
        <span className="badge" style={{ background: meta.color }}>
          {meta.label}
        </span>
        <div className="meta" style={{ marginTop: 4 }}>
          {formatTime(call.started_at)}
        </div>
      </div>
    </li>
  );
}

export default function LiveCallFeed({ filters }: Props) {
  const { data, isLoading, isError, error } = useCalls(filters);
  const items = data?.items ?? [];

  return (
    <div className="feed">
      <div className="card-head">
        <h2>Live call feed</h2>
      </div>
      <QueryState
        isLoading={isLoading}
        isError={isError}
        error={error}
        isEmpty={items.length === 0}
        emptyLabel="No calls match the current filters yet."
      >
        <ul>
          {items.map((call) => (
            <CallRow key={call.id} call={call} />
          ))}
        </ul>
      </QueryState>
    </div>
  );
}
