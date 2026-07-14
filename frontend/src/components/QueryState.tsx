// Shared loading / error / empty rendering so every widget handles all three
// states consistently (CLAUDE.md §11). Empty is common when filters exclude
// everything — we show a message rather than a broken chart.

import type { ReactNode } from 'react';

interface Props {
  isLoading: boolean;
  isError: boolean;
  error?: unknown;
  isEmpty?: boolean;
  emptyLabel?: string;
  children: ReactNode;
}

export default function QueryState({
  isLoading,
  isError,
  error,
  isEmpty,
  emptyLabel = 'No data for the selected filters.',
  children,
}: Props) {
  if (isLoading) return <div className="state">Loading…</div>;
  if (isError) {
    const message = error instanceof Error ? error.message : 'Something went wrong.';
    return <div className="state error">Error: {message}</div>;
  }
  if (isEmpty) return <div className="state">{emptyLabel}</div>;
  return <>{children}</>;
}
