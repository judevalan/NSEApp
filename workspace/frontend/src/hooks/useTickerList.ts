import { useCallback, useEffect, useState } from 'react';
import { describeApiError, isCancel, listTickers } from '../services/api';
import type { TickerListResponse, TickerSort } from '../types/api';

export interface UseTickerListParams {
  q?: string;
  sector?: string;
  sort?: TickerSort;
  page?: number;
  pageSize?: number;
}

export interface TickerListState {
  data: TickerListResponse | null;
  loading: boolean;
  error: string | null;
  retry: () => void;
}

// Server-driven paginated/filtered list. Every parameter change refetches; a
// new fetch cancels the previous one so out-of-order responses cannot win.
export function useTickerList({
  q,
  sector,
  sort = 'ticker',
  page = 1,
  pageSize = 20,
}: UseTickerListParams): TickerListState {
  const [data, setData] = useState<TickerListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      setLoading(true);
      setError(null);

      listTickers({ q, sector, sort, page, pageSize, signal: controller.signal })
        .then((response) => {
          setData(response);
          setLoading(false);
        })
        .catch((err: unknown) => {
          if (isCancel(err)) return;
          setError(describeApiError(err));
          setLoading(false);
        });
    }, 0);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [q, sector, sort, page, pageSize, reloadKey]);

  const retry = useCallback(() => setReloadKey((key) => key + 1), []);

  return { data, loading, error, retry };
}
