import axios from 'axios';
import { useEffect, useState } from 'react';
import { listTickers, listSectors } from '../services/api';
import type { TickerListResponse } from '../types/api';

/** Provides dashboard overview data derived from the ticker catalog.
 *
 *  - `total`: total number of tickers in the catalog (from /api/tickers, page 1)
 *  - `sectors`: distinct sector names (from /health/catalog scan)
 *  - `sector_counts`: map of sector name → count (derived from catalog scan)
 *  - `featured_tickers`: a small sample of popular tickers for the featured grid
 */
export function useCatalogOverview() {
  const [total, setTotal] = useState<number | undefined>(undefined);
  const [sectors, setSectors] = useState<string[]>([]);
  const [sectorCounts, setSectorCounts] = useState<Record<string, number>>({});
  const [featured, setFeatured] = useState<
    Array<{ ticker: string; company_name: string; sector: string } | undefined>
  >(undefined);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    let cancelled = false;

    const fetch = async () => {
      setLoading(true);
      setError(null);

      try {
        // 1. Get first page of tickers to compute total and sector counts
        const list: TickerListResponse = await listTickers({
          page: 1,
          pageSize: 200,
          signal: controller.signal,
        });
        setTotal(list.total);

        // 2. Collect sector names
        const foundSectors = new Set<string>();
        list.items.forEach((item) => {
          if (item.sector) foundSectors.add(item.sector);
        });
        const sectorArray = Array.from(foundSectors).sort();
        setSectors(sectorArray);

        // 3. Compute sector counts
        const counts: Record<string, number> = {};
        list.items.forEach((item) => {
          if (item.sector) counts[item.sector] = (counts[item.sector] || 0) + 1;
        });
        setSectorCounts(counts);

        // 4. Featured tickers: first 6 from the catalog (alphabetical, so a mix)
        const featuredItems = list.items
          .slice(0, 6)
          .map((item) => ({
            ticker: item.ticker,
            company_name: item.company_name,
            sector: item.sector,
          }));
        setFeatured(featuredItems);

        if (!cancelled) setLoading(false);
      } catch (err: unknown) {
        if (axios.isCancel(err) || (axios.isAxiosError(err) && err.code === 'ERR_CANCELED')) {
          return;
        }
        setError(
          err instanceof Error ? err.message : 'Failed to load catalog overview'
        );
        if (!cancelled) setLoading(false);
      }
    };

    fetch();

    return () => {
      cancelled = true;
      controller.abort();
    };
  }, []);

  return { total, sectors, sector_counts: sectorCounts, featured_tickers: featured, loading, error };
}
