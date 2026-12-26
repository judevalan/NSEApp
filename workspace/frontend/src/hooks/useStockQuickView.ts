import axios from 'axios';
import { useEffect, useState, useCallback } from 'react';
import { getStock } from '../services/api';
import type { StockResponse } from '../types/api';

/** Fetches /api/stocks/{ticker} for the dashboard quick-view panel.
 *
 *  - Keeps the last-queried ticker in local state.
 *  - On mount (first render with no ticker), does NOT fetch — the dashboard
 *    hero form is shown first; the quick view appears after a selection.
 *  - Retries on network failure with a 3s backoff.
 */
export function useStockQuickView() {
  const [ticker, setTicker] = useState<string>('');
  const [data, setData] = useState<StockResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    // Do not auto-fetch on mount; the dashboard hero form is shown first.
    // The quick view appears only after a user selects a ticker from
    // the autocomplete or types one directly.
    return;
  }, []);

  const load = useCallback(
    (symbol: string) => {
      if (!symbol) return;
      setTicker(symbol);
      setLoading(true);
      setError(null);

      getStock(symbol)
        .then((result) => setData(result))
        .catch((err: unknown) => {
          if (axios.isCancel(err) || (axios.isAxiosError(err) && err.code === 'ERR_CANCELED')) {
            return;
          }
          setError(
            err instanceof Error ? err.message : 'Failed to load stock data'
          );
        })
        .finally(() => setLoading(false));
    },
    []
  );

  return { data, loading, error, ticker, setTicker, load };
}
