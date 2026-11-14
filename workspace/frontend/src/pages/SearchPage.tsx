import { useNavigate, useSearchParams } from 'react-router-dom';
import { AlertCircle, ChevronLeft, ChevronRight, Loader2, SearchX } from 'lucide-react';
import { TickerSearchBox } from '../components/TickerSearchBox';
import { TickerResultList } from '../components/TickerResultList';
import { useTickerList } from '../hooks/useTickerList';
import { useSectors } from '../hooks/useSectors';
import type { TickerSort } from '../types/api';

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
    <div className="space-y-6">
      <div className="max-w-2xl">
        <TickerSearchBox
          key={q}
          initialValue={q}
          autoFocus={!hasActiveFilters}
          onSubmit={(query) => update({ q: query, page: undefined })}
          onSelectTicker={(ticker) => navigate(`/stock/${ticker}`)}
        />
      </div>

      <div className="flex flex-wrap items-end gap-4">
        <label className="text-sm text-gray-600">
          <span className="block mb-1 font-medium text-gray-700">Sector</span>
          <select
            value={sector}
            onChange={(event) => update({ sector: event.target.value, page: undefined })}
            className="border border-gray-300 rounded-lg px-3 py-2 bg-white focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
          >
            <option value="">All sectors</option>
            {sectors.map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </select>
        </label>

        <label className="text-sm text-gray-600">
          <span className="block mb-1 font-medium text-gray-700">Sort by</span>
          <select
            value={sort}
            onChange={(event) => update({ sort: event.target.value, page: undefined })}
            className="border border-gray-300 rounded-lg px-3 py-2 bg-white focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
          >
            <option value="relevance">Relevance</option>
            <option value="ticker">Ticker (A–Z)</option>
          </select>
        </label>

        {hasActiveFilters && (
          <button
            type="button"
            onClick={() => setParams(new URLSearchParams())}
            className="text-sm text-blue-600 hover:underline pb-2"
          >
            Clear filters
          </button>
        )}
      </div>

      {loading && !hasResults && (
        <div className="flex items-center justify-center py-12" role="status">
          <Loader2 className="w-8 h-8 text-blue-600 animate-spin" />
          <span className="sr-only">Loading tickers…</span>
        </div>
      )}

      {error && !loading && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-6 text-center">
          <AlertCircle className="w-10 h-10 text-red-400 mx-auto mb-2" />
          <h3 className="text-lg font-medium text-red-800">Could not load results</h3>
          <p className="text-red-600 mt-1">{error}</p>
          <button
            type="button"
            onClick={retry}
            className="mt-4 px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700"
          >
            Retry
          </button>
        </div>
      )}

      {!error && !loading && !hasResults && (
        <div className="bg-white border border-gray-200 rounded-lg p-8 text-center">
          <SearchX className="w-12 h-12 text-gray-300 mx-auto mb-3" />
          <h3 className="text-lg font-medium text-gray-800">No tickers found</h3>
          <p className="text-gray-500 mt-1">
            {q || sector
              ? 'Try a shorter query or clear the sector filter to broaden your search.'
              : 'No tickers are available to list right now.'}
          </p>
        </div>
      )}

      {hasResults && (
        <div className="space-y-4">
          <p className="text-sm text-gray-500" role="status">
            {total} result{total === 1 ? '' : 's'}
            {loading && (
              <span className="inline-flex items-center gap-1 ml-2 text-gray-400">
                <Loader2 className="w-3 h-3 animate-spin" /> updating…
              </span>
            )}
          </p>

          <TickerResultList
            items={items}
            query={q}
            onSelect={(ticker) => navigate(`/stock/${ticker}`)}
          />

          {totalPages > 1 && (
            <nav
              className="flex items-center justify-between"
              aria-label="Pagination"
            >
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => update({ page: page - 1 > 1 ? String(page - 1) : undefined })}
                className="flex items-center gap-1 px-3 py-2 rounded-lg border border-gray-300 bg-white text-sm disabled:opacity-50 disabled:cursor-not-allowed hover:bg-gray-50"
              >
                <ChevronLeft className="w-4 h-4" /> Previous
              </button>
              <span className="text-sm text-gray-600">
                Page {page} of {totalPages}
              </span>
              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() => update({ page: String(page + 1) })}
                className="flex items-center gap-1 px-3 py-2 rounded-lg border border-gray-300 bg-white text-sm disabled:opacity-50 disabled:cursor-not-allowed hover:bg-gray-50"
              >
                Next <ChevronRight className="w-4 h-4" />
              </button>
            </nav>
          )}
        </div>
      )}
    </div>
  );
}
