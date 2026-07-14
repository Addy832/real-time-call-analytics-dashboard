// Layout + composition only. Owns the shared filter state and starts the SSE
// stream once (via useCallStream); child widgets fetch their own slice through
// query hooks keyed by the same filters.

import { useCallStream } from '../hooks/useCallStream';
import { useFilters } from '../hooks/useFilters';
import ConversionChart from './ConversionChart';
import FilterBar from './FilterBar';
import KpiCards from './KpiCards';
import LiveCallFeed from './LiveCallFeed';
import VolumeChart from './VolumeChart';

export default function Dashboard() {
  const { filters, patchFilters, setFilters } = useFilters();
  // Single SSE subscription for the whole app; prepends to the feed cache and
  // debounce-refreshes metrics. `connected` drives the live indicator.
  const { connected } = useCallStream(filters);

  return (
    <div className="app">
      <header className="app-header">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <div>
            <h1>Call Analytics</h1>
            <p>
              Inbound call performance by campaign — which drive calls, conversions, and misses.
            </p>
          </div>
          <span className="stream-status">
            <span className={`dot ${connected ? 'live' : ''}`} />
            {connected ? 'Live' : 'Reconnecting…'}
          </span>
        </div>
      </header>

      <FilterBar filters={filters} patchFilters={patchFilters} onReset={() => setFilters({})} />

      <KpiCards filters={filters} />

      <div className="grid-2">
        <VolumeChart filters={filters} />
        <ConversionChart filters={filters} />
      </div>

      <LiveCallFeed filters={filters} />
    </div>
  );
}
