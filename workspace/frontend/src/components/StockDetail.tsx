import { AlertCircle, BarChart3, CheckCircle, Clock, DollarSign, Minus, Newspaper, Scale, TrendingUp } from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import type { StockResponse, ConfidenceLevel, ValuationData, Contribution } from '../types/api';

function getConfidenceInfo(confidence: number | null): ConfidenceLevel {
  if (confidence === null) return { label: 'Unknown', color: 'text-gray-400', bgColor: 'bg-gray-100' };
  if (confidence >= 0.8) return { label: 'High', color: 'text-green-600', bgColor: 'bg-green-100' };
  if (confidence >= 0.5) return { label: 'Medium', color: 'text-yellow-600', bgColor: 'bg-yellow-100' };
  return { label: 'Low', color: 'text-red-600', bgColor: 'bg-red-100' };
}

function ValuationBadge({ score }: { score: string | null }) {
  if (!score) return null;

  const styles: Record<string, string> = {
    'UNDERVALUED': 'bg-green-100 text-green-700 border-green-200',
    'FAIRLY_VALUED': 'bg-blue-100 text-blue-700 border-blue-200',
    'OVERVALUED': 'bg-red-100 text-red-700 border-red-200',
  };

  const labels: Record<string, string> = {
    'UNDERVALUED': '📈 Undervalued',
    'FAIRLY_VALUED': '⚖️ Fair Value',
    'OVERVALUED': '📉 Overvalued',
  };

  return (
    <span className={`px-3 py-1 rounded-full text-sm font-medium border ${styles[score] || 'bg-gray-100'}`}>
      {labels[score] || score}
    </span>
  );
}

function MetricCard({ label, value, icon: Icon }: { label: string; value: number | null; icon: LucideIcon }) {
  const displayValue = value !== null ? value.toFixed(2) : '—';
  const confidenceClass = value === null ? 'opacity-50' : '';

  return (
    <div className={`bg-white rounded-lg p-4 shadow-sm border border-gray-200 ${confidenceClass}`}>
      <div className="flex items-center gap-2 mb-2">
        <Icon className="w-4 h-4 text-gray-400" />
        <span className="text-xs text-gray-500 uppercase tracking-wide">{label}</span>
      </div>
      <div className="text-2xl font-bold text-gray-900">{displayValue}</div>
      {value === null && (
        <span className="text-xs text-red-500">Data unavailable</span>
      )}
    </div>
  );
}

// A null and a zero are different claims, so they are rendered differently.
// Anything the API could not support prints as an em dash with the reason
// attached, never as 0.00.
function fmt(value: number | null | undefined, digits = 2, prefix = ''): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—';
  return `${prefix}${value.toFixed(digits)}`;
}

function fmtPct(value: number | null | undefined, digits = 1): string {
  return fmt(value, digits, '%');
}

// Rates and growth arrive as fractions (0.085 = 8.5%), and the API nulls them
// when a DCF was never run. Both facts are handled here so a missing assumption
// can never be displayed as 0.0%.
function fmtRate(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—';
  return `${(value * 100).toFixed(2)}%`;
}

const CONTRIBUTION_LABELS: Record<string, string> = {
  pe_relative: 'P/E vs peers',
  pb_relative: 'P/B vs peers',
  dividend_yield: 'Dividend yield',
  leverage: 'Leverage',
  peg: 'PEG',
  quality: 'Quality',
  growth: 'Growth',
  justified_pe: 'Justified P/E',
  graham: 'Graham',
  peer_implied: 'Peer-implied value',
  dcf: 'DCF',
};

// An abstention gets its own row. Hiding it, or folding it into a zero
// contribution, is how a verdict resting on two signals gets read as one
// resting on twelve.
function ContributionRow({ contribution }: { contribution: Contribution }) {
  const { available, name, reason } = contribution;
  return (
    <div className={`px-3 py-2 border-b border-gray-100 last:border-b-0 ${available ? '' : 'bg-gray-50'}`}>
      <div className="flex items-center justify-between gap-2">
        <span className={`text-sm ${available ? 'text-gray-700' : 'text-gray-400'}`}>
          {CONTRIBUTION_LABELS[name] ?? name}
        </span>
        {available ? (
          <span className="text-sm font-medium tabular-nums text-gray-900">
            {fmt(contribution.score, 1)}
            {contribution.weighted_contribution !== null && (
              <span className="ml-2 text-xs text-gray-500">
                {fmt(contribution.weighted_contribution, 3)} weighted
              </span>
            )}
          </span>
        ) : (
          <span className="flex items-center gap-1 text-xs text-gray-400">
            <Minus className="w-3 h-3" />
            Not scored
          </span>
        )}
      </div>
      {!available && reason && (
        <p className="text-xs text-gray-400 mt-1">{reason}</p>
      )}
    </div>
  );
}

function ValuationPanel({ valuation }: { valuation: ValuationData }) {
  const assumptions = valuation.dcf_assumptions;
  const dcfReason = assumptions?.reason ?? null;
  const skipped = valuation.contributions.filter((c) => !c.available);
  const scored = valuation.contributions.filter((c) => c.available);

  return (
    <div className="bg-white rounded-lg border border-gray-200 shadow-sm p-5 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
          <Scale className="w-5 h-5" />
          Valuation Breakdown
        </h2>
        <ValuationBadge score={valuation.score ?? null} />
      </div>

      {valuation.reason && (
        <p className="text-sm text-gray-600">{valuation.reason}</p>
      )}

      {/* score_basis distinguishes a fair value from a cheap-or-expensive verdict. */}
      {valuation.score_basis && (
        <p className="text-xs uppercase tracking-wide text-gray-400">
          Basis: {valuation.score_basis.replace(/_/g, ' ')}
        </p>
      )}

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <div className="border border-gray-200 rounded-lg p-3">
          <div className="text-xs text-gray-500 uppercase tracking-wide">Fair value</div>
          <div className="text-xl font-bold text-gray-900">{fmt(valuation.intrinsic_value)}</div>
          {valuation.intrinsic_value === null && (
            <div className="text-xs text-gray-400 mt-1">Not estimable</div>
          )}
        </div>
        <div className="border border-gray-200 rounded-lg p-3">
          <div className="text-xs text-gray-500 uppercase tracking-wide">Range</div>
          <div className="text-xl font-bold text-gray-900 text-sm">
            {fmt(valuation.intrinsic_low)} – {fmt(valuation.intrinsic_high)}
          </div>
        </div>
        <div className="border border-gray-200 rounded-lg p-3">
          <div className="text-xs text-gray-500 uppercase tracking-wide">Upside</div>
          <div
            className={`text-xl font-bold ${
              valuation.upside_pct === null
                ? 'text-gray-400'
                : valuation.upside_pct >= 0
                  ? 'text-green-600'
                  : 'text-red-600'
            }`}
          >
            {valuation.upside_pct === null ? '—' : fmtPct(valuation.upside_pct * 100)}
          </div>
        </div>
        <div className="border border-gray-200 rounded-lg p-3">
          <div className="text-xs text-gray-500 uppercase tracking-wide">Composite</div>
          <div className="text-xl font-bold text-gray-900">{fmt(valuation.composite_score, 2)}</div>
        </div>
      </div>

      {/* The bands are thresholds on the composite score, not on price, and are
          labelled as such so a reader cannot mistake 0.3 for a ₹0.30 target. */}
      {(valuation.undervalued_band !== null || valuation.overvalued_band !== null) && (
        <div className="text-xs text-gray-500">
          Score bands: undervalued at or below{' '}
          <strong className="text-gray-700">{fmt(valuation.undervalued_band, 2)}</strong>, overvalued
          at or above{' '}
          <strong className="text-gray-700">{fmt(valuation.overvalued_band, 2)}</strong>.
          {valuation.score_basis === 'composite'
            ? ' The verdict uses the composite score.'
            : valuation.score_basis === 'fair_value'
              ? ' The verdict uses the fair value range instead, because the composite had no usable score.'
              : ''}
        </div>
      )}

      {/* The evidence behind the score, stated rather than implied. */}
      <div className="flex flex-wrap gap-x-6 gap-y-1 text-xs text-gray-500">
        <span>
          Confidence: <strong className="text-gray-700">{fmt(valuation.confidence, 0)}%</strong>
        </span>
        <span>
          Data coverage:{' '}
          <strong className="text-gray-700">
            {valuation.data_coverage === null
              ? '—'
              : fmtPct(valuation.data_coverage * 100, 0)}
          </strong>
        </span>
        <span>
          Signals scored: <strong className="text-gray-700">{scored.length} of {valuation.contributions.length}</strong>
        </span>
        {valuation.peer_sample_size !== null && valuation.peer_sample_size > 0 && (
          <span>
            Peer sample: <strong className="text-gray-700">{valuation.peer_sample_size}</strong>
          </span>
        )}
      </div>

      {assumptions && (
        <div className="bg-gray-50 rounded-lg p-3">
          <div className="text-xs font-medium text-gray-600 uppercase tracking-wide mb-2">
            DCF assumptions
          </div>
          {dcfReason ? (
            <p className="text-sm text-gray-500">{dcfReason}</p>
          ) : (
            <div className="grid grid-cols-2 md:grid-cols-4 gap-2 text-sm">
              <div>Discount rate: <strong>{fmtRate(assumptions.discount_rate)}</strong></div>
              <div>High growth: <strong>{fmtRate(assumptions.high_growth_rate)}</strong></div>
              <div>Terminal growth: <strong>{fmtRate(assumptions.terminal_growth_rate)}</strong></div>
              <div>Horizon: <strong>{assumptions.projection_horizon ?? '—'}y</strong></div>
            </div>
          )}
        </div>
      )}

      {valuation.peer_percentiles && Object.keys(valuation.peer_percentiles).length > 0 && (
        <div>
          <div className="text-xs font-medium text-gray-600 uppercase tracking-wide mb-2">
            Peer percentiles
          </div>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
            {Object.entries(valuation.peer_percentiles).map(([name, p]) => (
              <div key={name} className="border border-gray-200 rounded p-2 text-sm">
                <div className="text-gray-500 text-xs">{CONTRIBUTION_LABELS[name] ?? name}</div>
                <div className="font-medium">
                  {p.percentile === null ? '—' : `${p.percentile.toFixed(0)}th`}
                  <span className="text-xs text-gray-400"> of {p.sample_size}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {valuation.contributions.length > 0 && (
        <div>
          <div className="text-xs font-medium text-gray-600 uppercase tracking-wide mb-2">
            Signal contributions
          </div>
          <div className="border border-gray-200 rounded-lg divide-y divide-gray-100">
            {valuation.contributions.map((c) => (
              <ContributionRow key={c.name} contribution={c} />
            ))}
          </div>
        </div>
      )}

      {skipped.length > 0 && (
        <p className="text-xs text-gray-500">
          {skipped.length} of {valuation.contributions.length} signals could not be scored and
          were excluded from the composite; the remaining weights were normalised.
        </p>
      )}
    </div>
  );
}

export function StockDetail({ data }: { data: StockResponse }) {
  const confidenceInfo = getConfidenceInfo(data.metrics?.confidence ?? null);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-gray-900">{data.stock.company_name}</h1>
          <p className="text-gray-500">{data.stock.ticker} • {data.stock.sector}{data.stock.industry ? ` • ${data.stock.industry}` : ''} • {data.stock.exchange}</p>
        </div>
        <div className="flex flex-wrap gap-2 items-center">
          <ValuationBadge score={data.valuation?.score ?? null} />
          <span className={`px-3 py-1 rounded-full text-sm font-medium ${confidenceInfo.bgColor} ${confidenceInfo.color}`}>
            {confidenceInfo.label} Confidence
          </span>
        </div>
      </div>

      {/* Warnings */}
      {data.warnings.length > 0 && (
        <div className="bg-amber-50 border border-amber-200 rounded-lg p-4">
          <div className="flex items-start gap-2">
            <AlertCircle className="w-5 h-5 text-amber-600 mt-0.5" />
            <div>
              <h3 className="font-medium text-amber-800">Data Quality Notice</h3>
              <ul className="mt-1 text-sm text-amber-700 list-disc list-inside">
                {data.warnings.map((w, i) => <li key={i}>{w}</li>)}
              </ul>
            </div>
          </div>
        </div>
      )}

      {/* Metrics Grid */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-4">
        <MetricCard label="P/E Ratio" value={data.metrics?.pe_ratio ?? null} icon={TrendingUp} />
        <MetricCard label="P/B Ratio" value={data.metrics?.pb_ratio ?? null} icon={BarChart3} />
        <MetricCard label="Price/CF" value={data.metrics?.price_to_cash_flow ?? null} icon={DollarSign} />
        <MetricCard label="EPS" value={data.metrics?.eps ?? null} icon={TrendingUp} />
        <MetricCard label="Debt" value={data.metrics?.debt ? Number(data.metrics.debt) : null} icon={DollarSign} />
        <MetricCard label="Market Cap" value={data.stock.market_cap ? Number(data.stock.market_cap) : null} icon={BarChart3} />
        <MetricCard label="Dividend Yield" value={data.metrics?.dividend_yield ?? null} icon={DollarSign} />
        <MetricCard label="Beta" value={data.metrics?.beta ?? null} icon={TrendingUp} />
        <MetricCard label="ROE" value={data.metrics?.return_on_equity ?? null} icon={BarChart3} />
        <MetricCard label="Profit Margin" value={data.metrics?.profit_margin ?? null} icon={BarChart3} />
        <MetricCard label="Revenue Growth" value={data.metrics?.revenue_growth ?? null} icon={TrendingUp} />
      </div>

      {/* Valuation */}
      {data.valuation && <ValuationPanel valuation={data.valuation} />}

      {/* Data Freshness */}
      {data.data_freshness && (
        <div className="flex items-center gap-4 text-sm text-gray-500">
          <div className="flex items-center gap-1">
            <Clock className="w-4 h-4" />
            <span>Metrics: {data.data_freshness.metrics_age_minutes ?? '—'} min ago</span>
          </div>
          {data.data_freshness.cached && (
            <span className="flex items-center gap-1 text-blue-600">
              <CheckCircle className="w-4 h-4" />
              Cached
            </span>
          )}
        </div>
      )}

      {/* News */}
      {data.news && data.news.length > 0 && (
        <div>
          <h2 className="text-lg font-semibold text-gray-900 mb-3 flex items-center gap-2">
            <Newspaper className="w-5 h-5" />
            Recent News
          </h2>
          <div className="space-y-3">
            {data.news.map((article, i) => (
              <div key={i} className="bg-white rounded-lg p-4 shadow-sm border border-gray-200">
                {article.url ? (
                  <a href={article.url} target="_blank" rel="noreferrer" className="font-medium text-blue-700 hover:underline">
                    {article.headline}
                  </a>
                ) : (
                  <h3 className="font-medium text-gray-900">{article.headline}</h3>
                )}
                <p className="text-sm text-gray-600 mt-1">{article.summary}</p>
                <div className="flex items-center gap-2 mt-2 text-xs text-gray-500">
                  <span>{article.source}</span>
                  <span>•</span>
                  <span>{new Date(article.published_at).toLocaleDateString()}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
