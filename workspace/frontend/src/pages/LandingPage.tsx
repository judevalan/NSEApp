import { useCallback, useEffect } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import {
  ArrowRight,
  ArrowUpRight,
  TrendingUp,
  TrendingDown,
  Search,
  Clock,
  AlertCircle,
  Building2,
  LayoutGrid,
  RefreshCw,
  ShieldCheck,
  Database,
  BarChart3,
  ChevronRight,
  X,
} from 'lucide-react';
import { TickerSearchBox } from '../components/TickerSearchBox';
import { useRecentSearches } from '../hooks/useRecentSearches';
import { useMarketIndices } from '../hooks/useMarketIndices';
import { useCatalogOverview } from '../hooks/useCatalogOverview';
import { useStockQuickView } from '../hooks/useStockQuickView';
import type { MarketIndex, StockResponse } from '../types/api';
import { Badge, Card, MetricTile, Monogram, Skeleton } from '../components/ui';
import { formatIndex, formatSignedPercent, formatTime, formatRatio, verdictLabel, verdictTone } from '../lib/format';

const QUICK_PICKS = ['SBIN', 'TCS', 'HDFCBANK', 'INFY'];

function IndexCard({ index }: { index: MarketIndex }) {
  const positive = (index.change_pct ?? 0) >= 0;
  const hasChange = index.change_pct !== null && index.change_pct !== undefined;
  return (
    <div className="min-w-[180px] sm:min-w-0 flex-1 px-4 py-4 border-r border-white/10 last:border-r-0">
      <div className="flex items-center justify-between gap-2 mb-2">
        <span className="text-[11px] font-semibold uppercase tracking-[0.08em] text-slate-400 truncate">{index.name}</span>
        {hasChange && (
          <span className={`inline-flex items-center gap-1 text-[11px] font-medium ${positive ? 'text-emerald-400' : 'text-rose-400'}`}>
            {positive ? <TrendingUp className="w-3 h-3" aria-hidden="true" /> : <TrendingDown className="w-3 h-3" aria-hidden="true" />}
            {formatSignedPercent(index.change_pct, 2)}
          </span>
        )}
      </div>
      <div className="font-mono-nums text-xl sm:text-2xl font-semibold text-white tracking-tight" data-numeric="true">
        {index.value !== null ? formatIndex(index.value) : '—'}
      </div>
      <div className="mt-2 flex items-center justify-between gap-2">
        <span className="text-[11px] text-slate-500">{index.currency}</span>
        <span className="text-[11px] text-slate-500">{index.source === 'demo' ? 'Demo' : 'Live'}</span>
      </div>
    </div>
  );
}

function MarketRibbon() {
  const { data, loading, error, retry } = useMarketIndices();
  const indices = data?.indices ?? [];

  return (
    <section aria-label="Market benchmarks" className="bg-navy-950 border-b border-white/10">
      <div className="max-w-7xl mx-auto px-4 sm:px-6">
        <div className="flex items-center justify-between gap-4 py-3 border-b border-white/10">
          <div className="flex items-center gap-2">
            <span className="text-[11px] font-semibold uppercase tracking-[0.08em] text-slate-400">Market overview</span>
            {data?.as_of && <span className="text-[11px] text-slate-500">· As of {formatTime(data.as_of)}</span>}
          </div>
          {error && !data && (
            <button onClick={retry} className="text-xs text-slate-300 hover:text-white underline underline-offset-2">Retry</button>
          )}
        </div>

        {loading && !data ? (
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-0 py-1" role="status" aria-label="Loading market data">
            {[0, 1, 2, 3].map((i) => (
              <div key={i} className="px-4 py-4 border-r border-white/10 last:border-r-0 min-w-[180px]">
                <div className="skeleton h-3 w-20 mb-3 rounded" />
                <div className="skeleton h-7 w-28 mb-2 rounded" />
                <div className="skeleton h-3 w-16 rounded" />
              </div>
            ))}
          </div>
        ) : indices.length > 0 ? (
          <div className="flex overflow-x-auto lg:overflow-visible -mx-4 px-4 sm:mx-0 sm:px-0">
            {indices.map((idx) => <IndexCard key={idx.symbol} index={idx} />)}
          </div>
        ) : (
          <div className="py-4 text-sm text-slate-400 flex items-center gap-2">
            <AlertCircle className="w-4 h-4" aria-hidden="true" />
            <span>Market data is temporarily unavailable.</span>
          </div>
        )}

        {data && data.warnings.length > 0 && (
          <p className="pb-3 text-[11px] text-amber-300/80" role="status">{data.warnings[0]}</p>
        )}
      </div>
    </section>
  );
}

function Hero({
  onSubmit,
  onSelectTicker,
  recent,
}: {
  onSubmit: (q: string) => void;
  onSelectTicker: (t: string) => void;
  recent: string[];
}) {
  const { total, sector_counts, loading } = useCatalogOverview();
  const sectorCount = Object.keys(sector_counts).length;

  return (
    <section className="bg-white border-b border-border">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 py-10 sm:py-14">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-start">
          <div className="lg:col-span-7">
            <p className="text-[11px] font-semibold uppercase tracking-[0.1em] text-brand-600 mb-3">NSE Valuation Terminal</p>
            <h1 className="text-3xl sm:text-4xl lg:text-[44px] lg:leading-[48px] font-bold tracking-[-0.02em] text-ink-900 max-w-2xl">
              Know what a stock is worth.
            </h1>
            <p className="mt-4 text-base sm:text-lg text-ink-500 max-w-xl leading-7">
              Search any NSE-listed company to see fundamentals, valuation signals, and a clear fair-value snapshot.
            </p>

            <div className="mt-7 max-w-2xl">
              <TickerSearchBox
                onSubmit={onSubmit}
                onSelectTicker={onSelectTicker}
                autoFocus
                placeholder="Search ticker or company (e.g. SBIN, Tata)"
              />
            </div>

            <div className="mt-4 flex flex-wrap items-center gap-2">
              <span className="text-xs text-ink-400 mr-1">Popular:</span>
              {QUICK_PICKS.map((t) => (
                <button
                  key={t}
                  type="button"
                  onClick={() => onSelectTicker(t)}
                  className="px-3 py-1.5 text-xs font-medium rounded-full border border-border bg-surface-alt text-ink-700 hover:border-brand-600 hover:text-brand-700 hover:bg-brand-50 transition-colors"
                >
                  {t}
                </button>
              ))}
            </div>

            {recent.length > 0 && (
              <div className="mt-4 flex flex-wrap items-center gap-2 text-xs text-ink-500">
                <Clock className="w-3.5 h-3.5 text-ink-400" aria-hidden="true" />
                <span>Recent:</span>
                {recent.slice(0, 4).map((q) => (
                  <button key={q} type="button" onClick={() => onSelectTicker(q)} className="text-ink-700 hover:text-brand-700 underline underline-offset-2">
                    {q}
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="lg:col-span-5">
            <div className="bg-canvas border border-border rounded-2xl p-6">
              <div className="flex items-center justify-between mb-5">
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-500">Coverage</p>
                  <p className="mt-1 text-sm text-ink-500">Built for NSE fundamentals</p>
                </div>
                <div className="w-10 h-10 rounded-xl bg-brand-50 border border-brand-100 flex items-center justify-center text-brand-600">
                  <Database className="w-5 h-5" aria-hidden="true" />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div className="bg-white border border-border rounded-xl p-4">
                  <div className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-500">Tickers</div>
                  <div className="mt-2 text-2xl font-semibold text-ink-900 tabular-nums">{loading ? '—' : (total ?? 0).toLocaleString('en-IN')}</div>
                  <div className="mt-1 text-xs text-ink-500">NSE universe</div>
                </div>
                <div className="bg-white border border-border rounded-xl p-4">
                  <div className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-500">Sectors</div>
                  <div className="mt-2 text-2xl font-semibold text-ink-900 tabular-nums">{loading ? '—' : sectorCount}</div>
                  <div className="mt-1 text-xs text-ink-500">Industry groups</div>
                </div>
              </div>
              <div className="mt-5 space-y-3">
                <div className="flex items-start gap-3 text-sm text-ink-700">
                  <ShieldCheck className="w-4 h-4 text-gain mt-0.5 shrink-0" aria-hidden="true" />
                  <span>Valuation signals with confidence and data-quality notes.</span>
                </div>
                <div className="flex items-start gap-3 text-sm text-ink-700">
                  <BarChart3 className="w-4 h-4 text-brand-600 mt-0.5 shrink-0" aria-hidden="true" />
                  <span>Fundamentals, fair-value range, and peer context in one view.</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

function QuickView({ ticker, onClear }: { ticker: string; onClear: () => void }) {
  const { data: quickView, loading, error, load } = useStockQuickView();
  const navigate = useNavigate();

  useEffect(() => {
    if (ticker) load(ticker);
  }, [ticker, load]);

  return (
    <section aria-label="Stock quick view" className="max-w-7xl mx-auto px-4 sm:px-6 py-8">
      <div className="flex items-center justify-between gap-4 mb-4">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-500">Stock snapshot</p>
          <h2 className="mt-1 text-xl font-semibold text-ink-900 tracking-[-0.01em]">Quick view</h2>
        </div>
        <button
          type="button"
          onClick={onClear}
          className="inline-flex items-center gap-2 px-3 py-2 text-sm text-ink-600 hover:text-ink-900 hover:bg-gray-100 rounded-lg"
        >
          <X className="w-4 h-4" aria-hidden="true" /> Close
        </button>
      </div>

      {loading && !quickView ? (
        <Card className="p-0 overflow-hidden">
          <div className="p-6 border-b border-border">
            <div className="flex items-center gap-4">
              <Skeleton className="w-12 h-12 rounded-xl" />
              <div className="space-y-2 flex-1">
                <Skeleton className="h-6 w-56" />
                <Skeleton className="h-4 w-40" />
              </div>
            </div>
          </div>
          <div className="p-6 grid grid-cols-2 md:grid-cols-4 gap-4">
            {[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-24 rounded-xl" />)}
          </div>
        </Card>
      ) : error && !quickView ? (
        <Card className="border-loss-border bg-loss-bg">
          <div className="flex items-start gap-3">
            <AlertCircle className="w-5 h-5 text-loss mt-0.5" aria-hidden="true" />
            <div>
              <h3 className="text-sm font-semibold text-[#991b1b]">Could not load {ticker}</h3>
              <p className="mt-1 text-sm text-[#b42318]">{error}</p>
              <button onClick={() => load(ticker)} className="mt-3 text-sm font-medium text-brand-700 underline underline-offset-2">Try again</button>
            </div>
          </div>
        </Card>
      ) : quickView ? (
        <QuickViewCard data={quickView} onRefresh={() => load(ticker)} onOpen={() => navigate(`/stock/${quickView.stock.ticker}`)} />
      ) : null}
    </section>
  );
}

function QuickViewCard({ data, onRefresh, onOpen }: { data: StockResponse; onRefresh: () => void; onOpen: () => void }) {
  const { stock, metrics, valuation, warnings } = data;
  const tone = verdictTone(valuation?.score);

  return (
    <Card padding="none" className="overflow-hidden">
      <div className="p-5 sm:p-6 border-b border-border flex flex-wrap items-start justify-between gap-4">
        <div className="flex items-start gap-4 min-w-0">
          <Monogram text={stock.ticker} size="lg" />
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-2xl font-semibold text-ink-900 tracking-[-0.01em] truncate">{stock.company_name}</h3>
              {valuation?.score && <Badge tone={tone}>{verdictLabel(valuation.score)}</Badge>}
            </div>
            <p className="mt-1 text-sm text-ink-500">
              {stock.ticker} · {stock.sector}{stock.industry ? ` · ${stock.industry}` : ''} · {stock.exchange}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onRefresh}
            className="inline-flex items-center gap-2 px-3 py-2 text-sm font-medium text-ink-700 bg-white border border-border-strong rounded-lg hover:bg-gray-50"
          >
            <RefreshCw className="w-4 h-4" aria-hidden="true" /> Refresh
          </button>
          <button
            type="button"
            onClick={onOpen}
            className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium text-white bg-brand-600 rounded-lg hover:bg-brand-700 shadow-sm"
          >
            Open full report <ArrowRight className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>
      </div>

      <div className="p-5 sm:p-6 grid grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricTile label="P/E ratio" value={formatRatio(metrics?.pe_ratio)} hint="Price to earnings" />
        <MetricTile label="P/B ratio" value={formatRatio(metrics?.pb_ratio)} hint="Price to book" />
        <MetricTile label="ROE" value={metrics?.return_on_equity != null ? `${(metrics.return_on_equity * 100).toFixed(1)}%` : '—'} hint="Return on equity" />
        <MetricTile label="Dividend yield" value={metrics?.dividend_yield != null ? `${(metrics.dividend_yield * 100).toFixed(2)}%` : '—'} hint="Annual yield" />
      </div>

      {valuation && (
        <div className="px-5 sm:px-6 pb-5 sm:pb-6">
          <div className="bg-canvas border border-border rounded-xl p-5">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="max-w-2xl">
                <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-500">Valuation view</p>
                <p className="mt-2 text-sm text-ink-700 leading-6">{valuation.reason ?? 'Valuation assessment based on available fundamentals.'}</p>
              </div>
              <div className="grid grid-cols-2 gap-6">
                <div>
                  <div className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-500">Fair value</div>
                  <div className="mt-1 text-xl font-semibold text-ink-900 tabular-nums">{formatRatio(valuation.intrinsic_value)}</div>
                </div>
                <div>
                  <div className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-500">Upside</div>
                  <div className={`mt-1 text-xl font-semibold tabular-nums ${valuation.upside_pct == null ? 'text-ink-900' : valuation.upside_pct >= 0 ? 'text-gain' : 'text-loss'}`}>
                    {valuation.upside_pct == null ? '—' : `${(valuation.upside_pct * 100).toFixed(1)}%`}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {warnings && warnings.length > 0 && (
        <div className="px-5 sm:px-6 pb-6">
          <div className="bg-warn-bg border border-warn-border rounded-xl p-4 flex gap-3">
            <AlertCircle className="w-4 h-4 text-warn mt-0.5 shrink-0" aria-hidden="true" />
            <div>
              <p className="text-sm font-medium text-[#92400e]">Data quality note</p>
              <p className="mt-1 text-sm text-[#a15c07]">{warnings[0]}</p>
            </div>
          </div>
        </div>
      )}
    </Card>
  );
}

function FeaturedTickers({ onSelect }: { onSelect: (ticker: string) => void }) {
  const { featured_tickers, loading } = useCatalogOverview();

  return (
    <Card padding="none" className="overflow-hidden h-full">
      <div className="px-5 sm:px-6 py-5 border-b border-border flex items-center justify-between gap-4">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-500">Discover</p>
          <h2 className="mt-1 text-lg font-semibold text-ink-900">Featured tickers</h2>
        </div>
        <Link to="/search" className="text-sm font-medium text-brand-600 hover:text-brand-700 inline-flex items-center gap-1">
          View all <ChevronRight className="w-4 h-4" aria-hidden="true" />
        </Link>
      </div>
      {loading && !featured_tickers ? (
        <div className="p-4 space-y-3" role="status" aria-label="Loading featured tickers">
          {[0, 1, 2, 3, 4, 5].map((i) => <Skeleton key={i} className="h-14 rounded-lg" />)}
        </div>
      ) : featured_tickers && featured_tickers.length > 0 ? (
        <ul className="divide-y divide-border">
          {featured_tickers.map((item) => (
            <li key={item.ticker}>
              <button
                type="button"
                onClick={() => onSelect(item.ticker)}
                className="w-full px-5 sm:px-6 py-4 flex items-center gap-4 hover:bg-gray-50 transition-colors text-left group"
              >
                <Monogram text={item.ticker} size="md" />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-semibold text-ink-900">{item.ticker}</span>
                    {item.sector && <span className="hidden sm:inline text-[11px] text-ink-400">·</span>}
                    {item.sector && <span className="hidden sm:inline text-xs text-ink-500 truncate">{item.sector}</span>}
                  </div>
                  <div className="text-sm text-ink-500 truncate">{item.company_name}</div>
                </div>
                <ArrowUpRight className="w-4 h-4 text-ink-400 group-hover:text-brand-600 shrink-0" aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <div className="p-6 text-sm text-ink-500">No featured tickers available.</div>
      )}
    </Card>
  );
}

function SectorExplorer() {
  const { sector_counts, loading } = useCatalogOverview();
  const navigate = useNavigate();
  const entries = Object.entries(sector_counts).sort((a, b) => b[1] - a[1]);
  const max = entries.length > 0 ? entries[0][1] : 1;

  return (
    <Card padding="none" className="overflow-hidden h-full">
      <div className="px-5 sm:px-6 py-5 border-b border-border flex items-center justify-between gap-4">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-500">Browse</p>
          <h2 className="mt-1 text-lg font-semibold text-ink-900 flex items-center gap-2">
            <LayoutGrid className="w-4 h-4 text-ink-400" aria-hidden="true" /> Sectors
          </h2>
        </div>
      </div>
      {loading && entries.length === 0 ? (
        <div className="p-4 space-y-3" role="status" aria-label="Loading sectors">
          {[0, 1, 2, 3, 4].map((i) => <Skeleton key={i} className="h-10 rounded-lg" />)}
        </div>
      ) : entries.length > 0 ? (
        <ul className="p-3 space-y-1">
          {entries.slice(0, 8).map(([name, count]) => (
            <li key={name}>
              <button
                type="button"
                onClick={() => navigate(`/search?sector=${encodeURIComponent(name)}`)}
                className="w-full flex items-center gap-3 px-3 py-2.5 rounded-lg hover:bg-gray-50 transition-colors text-left group"
              >
                <span className="text-sm text-ink-700 group-hover:text-ink-900 flex-1 truncate">{name}</span>
                <span className="text-xs text-ink-400 tabular-nums w-8 text-right">{count}</span>
                <div className="w-16 h-1.5 bg-gray-100 rounded-full overflow-hidden hidden sm:block">
                  <div className="h-full bg-brand-600/70 rounded-full" style={{ width: `${Math.max(8, (count / max) * 100)}%` }} />
                </div>
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <div className="p-6 text-sm text-ink-500">No sector data available.</div>
      )}
      <div className="px-5 sm:px-6 py-4 border-t border-border bg-surface-alt">
        <Link to="/search" className="text-sm font-medium text-brand-600 hover:text-brand-700 inline-flex items-center gap-1">
          Browse all tickers <ArrowRight className="w-4 h-4" aria-hidden="true" />
        </Link>
      </div>
    </Card>
  );
}

function RecentSearchesPanel({ onSelect, recent, onClear }: { onSelect: (t: string) => void; recent: string[]; onClear: () => void }) {
  if (recent.length === 0) return null;
  return (
    <section aria-label="Recent searches" className="max-w-7xl mx-auto px-4 sm:px-6 pb-10">
      <div className="flex items-center justify-between gap-4 mb-3">
        <div className="flex items-center gap-2 text-sm font-medium text-ink-700">
          <Clock className="w-4 h-4 text-ink-400" aria-hidden="true" />
          Recent searches
        </div>
        <button type="button" onClick={onClear} className="text-xs text-ink-500 hover:text-ink-700 underline underline-offset-2">
          Clear
        </button>
      </div>
      <div className="flex flex-wrap gap-2">
        {recent.map((q) => (
          <button
            key={q}
            type="button"
            onClick={() => onSelect(q)}
            className="inline-flex items-center gap-2 px-3 py-2 bg-white border border-border rounded-lg text-sm text-ink-700 hover:border-brand-600 hover:text-brand-700 hover:bg-brand-50 transition-colors"
          >
            <span className="font-medium">{q}</span>
          </button>
        ))}
      </div>
    </section>
  );
}

export function LandingPage() {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const urlTicker = (params.get('ticker') ?? '').trim().toUpperCase();

  const { recent, add: addRecent, clear: clearRecent } = useRecentSearches();

  const selectTicker = useCallback((ticker: string) => {
    const symbol = ticker.trim().toUpperCase();
    if (!symbol) return;
    addRecent(symbol);
    setParams({ ticker: symbol });
  }, [addRecent, setParams]);

  const submitQuery = (query: string) => {
    const trimmed = query.trim();
    if (!trimmed) return;
    if (/^[A-Za-z0-9.&-]{1,20}$/.test(trimmed)) {
      selectTicker(trimmed);
    } else {
      navigate(`/search?q=${encodeURIComponent(trimmed)}`);
    }
  };

  const clearQuickView = () => {
    setParams({});
  };

  return (
    <div className="bg-canvas">
      <MarketRibbon />

      {!urlTicker ? (
        <Hero onSubmit={submitQuery} onSelectTicker={selectTicker} recent={recent} />
      ) : (
        <QuickView ticker={urlTicker} onClear={clearQuickView} />
      )}

      <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8 sm:py-10">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-7">
            <FeaturedTickers onSelect={selectTicker} />
          </div>
          <div className="lg:col-span-5">
            <SectorExplorer />
          </div>
        </div>
      </div>

      {!urlTicker && <RecentSearchesPanel recent={recent} onSelect={selectTicker} onClear={clearRecent} />}

      <div className="max-w-7xl mx-auto px-4 sm:px-6 pb-10">
        <div className="border border-border rounded-xl bg-white px-5 py-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-brand-50 border border-brand-100 flex items-center justify-center text-brand-600">
              <Search className="w-4 h-4" aria-hidden="true" />
            </div>
            <div>
              <p className="text-sm font-medium text-ink-900">Looking for a specific company?</p>
              <p className="text-sm text-ink-500">Browse the full NSE catalog by name, ticker, or sector.</p>
            </div>
          </div>
          <Link to="/search" className="inline-flex items-center gap-2 px-4 py-2.5 text-sm font-medium text-brand-700 bg-brand-50 hover:bg-brand-100 border border-brand-100 rounded-lg transition-colors">
            Open search <ArrowRight className="w-4 h-4" aria-hidden="true" />
          </Link>
        </div>
      </div>
    </div>
  );
}
