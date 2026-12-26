import axios from 'axios';
import { useCallback, useEffect, useState } from 'react';
import { getMarketIndices } from '../services/api';
import type { MarketIndicesResponse } from '../types/api';

/** Fetches /api/market/indices with automatic abort.
 *  - Demo mode (NSEAPP_MODE=demo): deterministic static data, no network.
 *  - Live mode: best-effort fetch; failures recorded as warnings in data.warnings.
 *  - On error state, sets an error string for UI display. Supports retry.
 */
export function useMarketIndices() {
  const [data, setData] = useState<MarketIndicesResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    const controller = new AbortController();

    const fetch = async () => {
      setLoading(true);
      setError(null);

      try {
        const result = await getMarketIndices({ signal: controller.signal });
        setData(result);
      } catch (err: unknown) {
        if (axios.isCancel(err) || (axios.isAxiosError(err) && err.code === 'ERR_CANCELED')) {
          return;
        }
        setError(err instanceof Error ? err.message : 'Failed to fetch market indices');
      } finally {
        setLoading(false);
      }
    };

    fetch();
    return () => controller.abort();
  }, [reloadKey]);

  const retry = useCallback(() => setReloadKey((key) => key + 1), []);

  return { data, loading, error, retry };
}
