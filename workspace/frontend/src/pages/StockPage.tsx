import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { AlertCircle, ArrowLeft, RefreshCw } from 'lucide-react';
import { StockDetail } from '../components/StockDetail';
import { describeApiError, getStock } from '../services/api';
import type { StockResponse } from '../types/api';
import { Card } from '../components/ui';

export function StockPage() {
  const { ticker = '' } = useParams<{ ticker: string }>();
  const symbol = ticker.toUpperCase();

  const [data, setData] = useState<StockResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    if (!symbol) return;
    setLoading(true);
    setError(null);
    getStock(symbol)
      .then((result) => {
        setData(result);
        setLoading(false);
      })
      .catch((err: unknown) => {
        setError(describeApiError(err));
        setData(null);
        setLoading(false);
      });
  }, [symbol]);

  useEffect(() => {
    const timer = window.setTimeout(load, 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  return (
    <div className="bg-canvas min-h-full">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6 sm:py-8 space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Link
              to="/search"
              className="inline-flex items-center gap-2 px-3 py-2 text-sm font-medium text-ink-700 bg-white border border-border rounded-lg hover:bg-gray-50 transition-colors"
            >
              <ArrowLeft className="w-4 h-4" aria-hidden="true" /> Back to search
            </Link>
            <span className="text-sm text-ink-400">/</span>
            <span className="text-sm font-medium text-ink-700">{symbol}</span>
          </div>
          <button
            type="button"
            onClick={load}
            disabled={loading}
            className="inline-flex items-center gap-2 px-4 py-2.5 bg-brand-600 text-white rounded-lg hover:bg-brand-700 disabled:opacity-50 text-sm font-medium shadow-sm transition-colors"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} aria-hidden="true" />
            Refresh
          </button>
        </div>

        {loading && (
          <div className="flex items-center justify-center py-20" role="status" aria-label="Loading stock">
            <div className="flex flex-col items-center gap-3">
              <div className="animate-spin rounded-full h-10 w-10 border-2 border-gray-200 border-t-brand-600" />
              <p className="text-sm text-ink-500">Loading {symbol}…</p>
            </div>
          </div>
        )}

        {error && !loading && (
          <Card className="border-loss-border bg-loss-bg text-center py-10">
            <AlertCircle className="w-10 h-10 text-loss mx-auto mb-3" aria-hidden="true" />
            <h3 className="text-lg font-semibold text-[#991b1b]">Error loading stock</h3>
            <p className="text-[#b42318] mt-1 text-sm">{error}</p>
            <button
              type="button"
              onClick={load}
              className="mt-5 px-4 py-2.5 bg-[#dc2626] text-white rounded-lg hover:bg-[#b91c1c] text-sm font-medium"
            >
              Try again
            </button>
          </Card>
        )}

        {data && !loading && <StockDetail data={data} />}
      </div>
    </div>
  );
}
