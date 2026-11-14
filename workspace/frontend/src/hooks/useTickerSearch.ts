import { useEffect, useState } from 'react';
import { describeApiError, isCancel, searchTickers } from '../services/api';
import type { TickerSuggestion } from '../types/api';

export interface TickerSearchState {
  suggestions: TickerSuggestion[];
  loading: boolean;
  error: string | null;
}

// Debounced typeahead. Requests are delayed by `delay` ms and the in-flight
// request is aborted whenever the query changes, so only the latest query's
// suggestions can ever be shown (stale responses are discarded).
export function useTickerSearch(query: string, delay = 250): TickerSearchState {
  const [suggestions, setSuggestions] = useState<TickerSuggestion[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const trimmed = query.trim();

  useEffect(() => {
    if (!trimmed) return;

    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      setLoading(true);
      setError(null);
      searchTickers(trimmed, controller.signal)
        .then((results) => {
          setSuggestions(results);
          setLoading(false);
        })
        .catch((err: unknown) => {
          if (isCancel(err)) return;
          setError(describeApiError(err));
          setSuggestions([]);
          setLoading(false);
        });
    }, delay);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [trimmed, delay]);

  // An empty query has no suggestions and is never "loading": the state is
  // derived rather than reset, so no setState happens synchronously in render.
  if (!trimmed) {
    return { suggestions: [], loading: false, error: null };
  }

  return { suggestions, loading, error };
}
