import { useNavigate, useSearchParams } from 'react-router-dom';
import { AlertCircle, ChevronLeft, ChevronRight, Loader2, SearchX, SlidersHorizontal } from 'lucide-react';
import { TickerSearchBox } from '../components/TickerSearchBox';
import { TickerResultList } from '../components/TickerResultList';
import { useTickerList } from '../hooks/useTickerList';
import { useSectors } from '../hooks/useSectors';
import type { TickerSort } from '../types/api';
import { Card, EmptyState } from '../components/ui';

const PAGE_SIZE = 20;

function asSort(value: string | null, hasQuery: boolean): TickerSort {
  if (value === 'ticker' || value === 'relevance') return value;
  return hasQuery ? 'relevance' : 'ticker';
}

export function SearchPage() {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const sectors = useSectors();

  const q = params.get('q') ?? '';
  const sector = params.get('sector') ?? '';
  const sort = asSort(params.get('sort'), q.trim().length > 0);
  const page = Math.max(1, Number(params.get('page')) || 1);

  const { data, loading, error, retry } = useTickerList({
    q,
    sector,
    sort,
    page,
    pageSize: PAGE_SIZE,
  });

  const update = (changes: Record<string, string | undefined>) => {
    const next = new URLSearchParams(params);
    Object.entries(changes).forEach(([key, value]) => {
      if (value === undefined || value === '') next.delete(key);
      else next.set(key, value);
    });
    setParams(next);
  };

  const items = data?.items ?? [];
  const total = data?.total ?? 0;
  const totalPages = data?.total_pages ?? 1;
  const hasResults = items.length > 0;
  const hasActiveFilters = Boolean(q || sector);

  return (
    <div className="bg-canvas min-h-full">
      <div className="border-b border-border bg-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8 sm:py-10">
          <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-brand-600 mb-2">NSE Catalog</p>
          <h1 className="text-3xl font-bold tracking-[-0.02em] text-ink-900">Find a company</h1>
          <p className="mt-2 text-ink-500 max-w-2xl">Search by ticker or company name, then filter by sector to narrow the universe.</p>
          <div className="mt-6 max-w-2xl">
            <TickerSearchBox
              key={q}
              initialValue={q}
              autoFocus={!hasActiveFilters}
              onSubmit={(query) => update({ q: query, page: undefined })}
              onSelectTicker={(ticker) => navigate(`/stock/${ticker}`)}
            />
          </div>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6 sm:py-8 space-y-5">
        <Card padding="sm" className="flex flex-wrap items-end gap-4">
          <div className="flex items-center gap-2 text-sm font-medium text-ink-700 mr-2">
            <SlidersHorizontal className="w-4 h-4 text-ink-400" aria-hidden="true" />
            Filters
          </div>

          <label className="text-sm text-ink-600">
            <span className="block mb-1.5 font-medium text-ink-700">Sector</span>
            <select
              value={sector}
              onChange={(event) => update({ sector: event.target.value, page: undefined })}
              className="min-w-[180px] border border-border-strong rounded-lg px-3 py-2.5 bg-white text-sm text-ink-900 focus:ring-4 focus:ring-brand-600/10 focus:border-brand-600"
            >
              <option value="">All sectors</option>
              {sectors.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </label>

          <label className="text-sm text-ink-600">
            <span className="block mb-1.5 font-medium text-ink-700">Sort by</span>
            <select
              value={sort}
              onChange={(event) => update({ sort: event.target.value, page: undefined })}
              className="min-w-[160px] border border-border-strong rounded-lg px-3 py-2.5 bg-white text-sm text-ink-900 focus:ring-4 focus:ring-brand-600/10 focus:border-brand-600"
            >
              <option value="relevance">Relevance</option>
              <option value="ticker">Ticker (A–Z)</option>
            </select>
          </label>

          {hasActiveFilters && (
            <button
              type="button"
              onClick={() => setParams(new URLSearchParams())}
              className="text-sm font-medium text-brand-600 hover:text-brand-700 pb-2.5"
            >
              Clear filters
            </button>
          )}

        </Card>

        {loading && !hasResults && (
          <div className="flex items-center justify-center py-16" role="status">
            <Loader2 className="w-8 h-8 text-brand-600 animate-spin" />
            <span className="sr-only">Loading tickers…</span>
          </div>
        )}

        {error && !loading && (
          <Card className="border-loss-border bg-loss-bg text-center py-10">
            <AlertCircle className="w-10 h-10 text-loss mx-auto mb-3" aria-hidden="true" />
            <h3 className="text-lg font-semibold text-[#991b1b]">Could not load results</h3>
            <p className="text-[#b42318] mt-1 text-sm">{error}</p>
            <button
              type="button"
              onClick={retry}
              className="mt-5 px-4 py-2.5 bg-[#dc2626] text-white rounded-lg hover:bg-[#b91c1c] text-sm font-medium"
            >
              Retry
            </button>
          </Card>
        )}

        {!error && !loading && !hasResults && (
          <EmptyState
            icon={<SearchX className="w-6 h-6" />}
            title="No tickers found"
            description={q || sector
              ? 'Try a shorter query or clear the sector filter to broaden your search.'
              : 'No tickers are available to list right now.'}
            action={hasActiveFilters ? (
              <button type="button" onClick={() => setParams(new URLSearchParams())} className="text-sm font-medium text-brand-600 hover:text-brand-700">
                Clear filters
              </button>
            ) : undefined}
          />
        )}

        {hasResults && (
          <div className="space-y-4">
            <p className="text-sm text-ink-500" role="status">
              {total} result{total === 1 ? '' : 's'}
              {loading && (
                <span className="inline-flex items-center gap-1.5 ml-2 text-ink-400">
                  <Loader2 className="w-3.5 h-3.5 animate-spin" /> updating…
                </span>
              )}
            </p>

            <TickerResultList
              items={items}
              query={q}
              onSelect={(ticker) => navigate(`/stock/${ticker}`)}
            />

            {totalPages > 1 && (
              <nav className="flex items-center justify-between gap-4 pt-2" aria-label="Pagination">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => update({ page: page - 1 > 1 ? String(page - 1) : undefined })}
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-border-strong bg-white text-sm font-medium text-ink-700 disabled:opacity-50 disabled:cursor-not-allowed hover:bg-gray-50"
                >
                  <ChevronLeft className="w-4 h-4" /> Previous
                </button>
                <span className="text-sm text-ink-500 tabular-nums">
                  Page {page} of {totalPages}
                </span>
                <button
                  type="button"
                  disabled={page >= totalPages}
                  onClick={() => update({ page: String(page + 1) })}
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-border-strong bg-white text-sm font-medium text-ink-700 disabled:opacity-50 disabled:cursor-not-allowed hover:bg-gray-50"
                >
                  Next <ChevronRight className="w-4 h-4" />
                </button>
              </nav>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
