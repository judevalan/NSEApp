import { AlertCircle, BarChart3, CheckCircle, Clock, DollarSign, Minus, Newspaper, Scale, TrendingUp, Percent, Activity, Shield } from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import type { StockResponse, ValuationData, Contribution } from '../types/api';
import { Badge, Card, Monogram, MetricTile } from './ui';
import { formatRatio, verdictLabel, verdictTone } from '../lib/format';

function getConfidenceInfo(confidence: number | null): { label: string; tone: 'gain' | 'warn' | 'loss' | 'neutral' } {
  if (confidence === null) return { label: 'Unknown', tone: 'neutral' };
  if (confidence >= 0.8) return { label: 'High confidence', tone: 'gain' };
  if (confidence >= 0.5) return { label: 'Medium confidence', tone: 'warn' };
  return { label: 'Low confidence', tone: 'loss' };
}

function fmt(value: number | null | undefined, digits = 2, prefix = ''): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—';
  return `${prefix}${value.toFixed(digits)}`;
}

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

function ContributionRow({ contribution }: { contribution: Contribution }) {
  const { available, name, reason } = contribution;
  return (
    <div className={`px-4 py-3 ${available ? '' : 'bg-gray-50/70'}`}>
      <div className="flex items-center justify-between gap-3">
        <span className={`text-sm ${available ? 'text-ink-700' : 'text-ink-400'}`}>
          {CONTRIBUTION_LABELS[name] ?? name}
        </span>
        {available ? (
          <span className="text-sm font-medium tabular-nums text-ink-900">
            {fmt(contribution.score, 1)}
            {contribution.weighted_contribution !== null && (
              <span className="ml-2 text-xs text-ink-500 font-normal">
                {fmt(contribution.weighted_contribution, 3)} weighted
              </span>
            )}
          </span>
        ) : (
          <span className="inline-flex items-center gap-1.5 text-xs text-ink-400">
            <Minus className="w-3.5 h-3.5" aria-hidden="true" />
            Not scored
          </span>
        )}
      </div>
      {!available && reason && <p className="text-xs text-ink-400 mt-1.5 leading-5">{reason}</p>}
    </div>
  );
}

function ValuationPanel({ valuation }: { valuation: ValuationData }) {
  const assumptions = valuation.dcf_assumptions;
  const dcfReason = assumptions?.reason ?? null;
  const scored = valuation.contributions.filter((c) => c.available);
  const tone = verdictTone(valuation.score);

  return (
    <Card padding="none" className="overflow-hidden">
      <div className="px-5 sm:px-6 py-5 border-b border-border flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-ink-900">
            <Scale className="w-5 h-5 text-ink-500" aria-hidden="true" />
            <h2 className="text-lg font-semibold tracking-[-0.01em]">Valuation breakdown</h2>
          </div>
          {valuation.reason && <p className="mt-2 text-sm text-ink-500 max-w-3xl leading-6">{valuation.reason}</p>}
          {valuation.score_basis && (
            <p className="mt-2 text-[11px] uppercase tracking-[0.08em] text-ink-400 font-semibold">
              Basis: {valuation.score_basis.replace(/_/g, ' ')}
            </p>
          )}
        </div>
        {valuation.score && <Badge tone={tone}>{verdictLabel(valuation.score)}</Badge>}
      </div>

      <div className="p-5 sm:p-6 grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-canvas border border-border rounded-xl p-4">
          <div className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-500">Fair value</div>
          <div className="mt-2 text-2xl font-semibold text-ink-900 tabular-nums">{fmt(valuation.intrinsic_value)}</div>
          {valuation.intrinsic_value === null && <div className="mt-1 text-xs text-ink-400">Not estimable</div>}
        </div>
        <div className="bg-canvas border border-border rounded-xl p-4">
          <div className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-500">Range</div>
          <div className="mt-2 text-xl font-semibold text-ink-900 tabular-nums">{fmt(valuation.intrinsic_low)} – {fmt(valuation.intrinsic_high)}</div>
          <div className="mt-1 text-xs text-ink-400">Low to high estimate</div>
        </div>
        <div className="bg-canvas border border-border rounded-xl p-4">
          <div className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-500">Upside</div>
          <div className={`mt-2 text-2xl font-semibold tabular-nums ${valuation.upside_pct === null ? 'text-ink-400' : valuation.upside_pct >= 0 ? 'text-gain' : 'text-loss'}`}>
            {valuation.upside_pct === null ? '—' : `${(valuation.upside_pct * 100).toFixed(1)}%`}
          </div>
          <div className="mt-1 text-xs text-ink-400">vs. fair value</div>
        </div>
        <div className="bg-canvas border border-border rounded-xl p-4">
          <div className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-500">Composite score</div>
          <div className="mt-2 text-2xl font-semibold text-ink-900 tabular-nums">{fmt(valuation.composite_score, 2)}</div>
          <div className="mt-1 text-xs text-ink-400">Model score</div>
        </div>
      </div>

      {(valuation.undervalued_band !== null || valuation.overvalued_band !== null) && (
        <div className="px-5 sm:px-6 pb-5">
          <div className="text-xs text-ink-500 bg-surface-alt border border-border rounded-lg px-4 py-3 leading-5">
            Score bands: undervalued at or below <strong className="text-ink-700">{fmt(valuation.undervalued_band, 2)}</strong>, overvalued at or above <strong className="text-ink-700">{fmt(valuation.overvalued_band, 2)}</strong>.
            {valuation.score_basis === 'composite' ? ' The verdict uses the composite score.' : valuation.score_basis === 'fair_value' ? ' The verdict uses the fair value range because the composite had no usable score.' : ''}
          </div>
        </div>
      )}

      <div className="px-5 sm:px-6 pb-5 flex flex-wrap gap-x-6 gap-y-2 text-xs text-ink-500">
        <span>Confidence: <strong className="text-ink-700 tabular-nums">{fmt(valuation.confidence, 0)}%</strong></span>
        <span>Data coverage: <strong className="text-ink-700 tabular-nums">{valuation.data_coverage === null ? '—' : `${(valuation.data_coverage * 100).toFixed(0)}%`}</strong></span>
        <span>Signals scored: <strong className="text-ink-700 tabular-nums">{scored.length} of {valuation.contributions.length}</strong></span>
        {valuation.peer_sample_size !== null && valuation.peer_sample_size > 0 && (
          <span>Peer sample: <strong className="text-ink-700 tabular-nums">{valuation.peer_sample_size}</strong></span>
        )}
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6 px-5 sm:px-6 pb-6">
        <div>
          <div className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-500 mb-3">Signal contributions</div>
          {valuation.contributions.length > 0 ? (
            <div className="border border-border rounded-xl divide-y divide-border overflow-hidden bg-white">
              {valuation.contributions.map((c) => (
                <ContributionRow key={c.name} contribution={c} />
              ))}
            </div>
          ) : (
            <div className="text-sm text-ink-500 border border-border rounded-xl p-4 bg-surface-alt">No signal contributions available.</div>
          )}
          {valuation.contributions.length > 0 && (
            <p className="mt-3 text-xs text-ink-500 leading-5">
              {valuation.contributions.filter((c) => !c.available).length} of {valuation.contributions.length} signals could not be scored and were excluded from the composite; the remaining weights were normalised.
            </p>
          )}
        </div>

        <div className="space-y-5">
          {assumptions && (
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-500 mb-3">DCF assumptions</div>
              <div className="bg-surface-alt border border-border rounded-xl p-4">
                {dcfReason ? (
                  <p className="text-sm text-ink-500 leading-6">{dcfReason}</p>
                ) : (
                  <div className="grid grid-cols-2 gap-3 text-sm">
                    <div className="flex justify-between gap-3"><span className="text-ink-500">Discount rate</span><strong className="text-ink-900 tabular-nums">{fmtRate(assumptions.discount_rate)}</strong></div>
                    <div className="flex justify-between gap-3"><span className="text-ink-500">High growth</span><strong className="text-ink-900 tabular-nums">{fmtRate(assumptions.high_growth_rate)}</strong></div>
                    <div className="flex justify-between gap-3"><span className="text-ink-500">Terminal growth</span><strong className="text-ink-900 tabular-nums">{fmtRate(assumptions.terminal_growth_rate)}</strong></div>
                    <div className="flex justify-between gap-3"><span className="text-ink-500">Horizon</span><strong className="text-ink-900 tabular-nums">{assumptions.projection_horizon ?? '—'}y</strong></div>
                  </div>
                )}
              </div>
            </div>
          )}

          {valuation.peer_percentiles && Object.keys(valuation.peer_percentiles).length > 0 && (
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-500 mb-3">Peer percentiles</div>
              <div className="grid grid-cols-2 gap-3">
                {Object.entries(valuation.peer_percentiles).map(([name, p]) => (
                  <div key={name} className="border border-border rounded-xl p-3 bg-white">
                    <div className="text-xs text-ink-500">{CONTRIBUTION_LABELS[name] ?? name}</div>
                    <div className="mt-1 font-semibold text-ink-900 tabular-nums">
                      {p.percentile === null ? '—' : `${p.percentile.toFixed(0)}th`}
                      <span className="text-xs text-ink-400 font-normal ml-1">of {p.sample_size}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </Card>
  );
}

export function StockDetail({ data }: { data: StockResponse }) {
  const { stock, metrics, valuation, news, data_freshness, warnings } = data;
  const confidenceInfo = getConfidenceInfo(metrics?.confidence ?? null);
  const tone = verdictTone(valuation?.score);

  return (
    <div className="space-y-6">
      <Card padding="lg" className="overflow-hidden">
        <div className="flex flex-wrap items-start justify-between gap-6">
          <div className="flex items-start gap-4 min-w-0">
            <Monogram text={stock.ticker} size="lg" />
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-3">
                <h1 className="text-2xl sm:text-3xl font-bold tracking-[-0.02em] text-ink-900">{stock.company_name}</h1>
                {valuation?.score && <Badge tone={tone}>{verdictLabel(valuation.score)}</Badge>}
              </div>
              <p className="mt-2 text-sm text-ink-500 flex flex-wrap items-center gap-x-2 gap-y-1">
                <span className="font-medium text-ink-700">{stock.ticker}</span>
                <span className="text-ink-300">·</span>
                <span>{stock.sector}</span>
                {stock.industry && <><span className="text-ink-300">·</span><span>{stock.industry}</span></>}
                <span className="text-ink-300">·</span>
                <span>{stock.exchange}</span>
              </p>
            </div>
          </div>
          <div className="flex flex-wrap gap-2 items-center">
            <Badge tone={confidenceInfo.tone} dot>{confidenceInfo.label}</Badge>
            {metrics?.source && <Badge tone="neutral">Source: {metrics.source}</Badge>}
          </div>
        </div>

        {data_freshness && (
          <div className="mt-6 pt-5 border-t border-border flex flex-wrap items-center gap-x-5 gap-y-2 text-sm text-ink-500">
            <div className="flex items-center gap-2">
              <Clock className="w-4 h-4 text-ink-400" aria-hidden="true" />
              <span>Metrics: <span className="text-ink-700 font-medium tabular-nums">{data_freshness.metrics_age_minutes ?? '—'} min ago</span></span>
            </div>
            {data_freshness.cached && (
              <span className="inline-flex items-center gap-1.5 text-brand-700">
                <CheckCircle className="w-4 h-4" aria-hidden="true" />
                Cached
              </span>
            )}
          </div>
        )}
      </Card>

      {warnings.length > 0 && (
        <div className="bg-warn-bg border border-warn-border rounded-xl p-4 sm:p-5">
          <div className="flex items-start gap-3">
            <AlertCircle className="w-5 h-5 text-warn mt-0.5 shrink-0" aria-hidden="true" />
            <div>
              <h3 className="font-semibold text-[#92400e]">Data quality notice</h3>
              <ul className="mt-2 text-sm text-[#a15c07] space-y-1 list-disc list-inside">
                {warnings.map((w, i) => <li key={i}>{w}</li>)}
              </ul>
            </div>
          </div>
        </div>
      )}

      <div>
        <div className="flex items-center justify-between gap-4 mb-4">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-500">Fundamentals</p>
            <h2 className="mt-1 text-lg font-semibold text-ink-900">Key metrics</h2>
          </div>
        </div>
        <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-5 gap-4">
          <MetricTile label="P/E ratio" value={formatRatio(metrics?.pe_ratio)} icon={<TrendingUp className="w-4 h-4" />} />
          <MetricTile label="P/B ratio" value={formatRatio(metrics?.pb_ratio)} icon={<BarChart3 className="w-4 h-4" />} />
          <MetricTile label="Price / CF" value={formatRatio(metrics?.price_to_cash_flow)} icon={<Activity className="w-4 h-4" />} />
          <MetricTile label="EPS" value={formatRatio(metrics?.eps)} icon={<DollarSign className="w-4 h-4" />} />
          <MetricTile label="ROE" value={metrics?.return_on_equity != null ? `${(metrics.return_on_equity * 100).toFixed(1)}%` : '—'} icon={<Percent className="w-4 h-4" />} />
          <MetricTile label="Profit margin" value={metrics?.profit_margin != null ? `${(metrics.profit_margin * 100).toFixed(1)}%` : '—'} icon={<BarChart3 className="w-4 h-4" />} />
          <MetricTile label="Revenue growth" value={metrics?.revenue_growth != null ? `${(metrics.revenue_growth * 100).toFixed(1)}%` : '—'} icon={<TrendingUp className="w-4 h-4" />} />
          <MetricTile label="Dividend yield" value={metrics?.dividend_yield != null ? `${(metrics.dividend_yield * 100).toFixed(2)}%` : '—'} icon={<DollarSign className="w-4 h-4" />} />
          <MetricTile label="Beta" value={formatRatio(metrics?.beta)} icon={<Activity className="w-4 h-4" />} />
          <MetricTile label="Debt" value={metrics?.debt ? String(metrics.debt) : '—'} icon={<Shield className="w-4 h-4" />} />
        </div>
      </div>

      {valuation && <ValuationPanel valuation={valuation} />}

      {news && news.length > 0 && (
        <Card padding="none" className="overflow-hidden">
          <div className="px-5 sm:px-6 py-5 border-b border-border">
            <div className="flex items-center gap-2">
              <Newspaper className="w-5 h-5 text-ink-500" aria-hidden="true" />
              <h2 className="text-lg font-semibold text-ink-900">Recent news</h2>
            </div>
          </div>
          <div className="divide-y divide-border">
            {news.map((article, i) => (
              <div key={i} className="p-5 sm:p-6 hover:bg-gray-50/50 transition-colors">
                {article.url ? (
                  <a href={article.url} target="_blank" rel="noreferrer" className="font-medium text-ink-900 hover:text-brand-700 leading-6">
                    {article.headline}
                  </a>
                ) : (
                  <h3 className="font-medium text-ink-900 leading-6">{article.headline}</h3>
                )}
                <p className="text-sm text-ink-500 mt-2 leading-6">{article.summary}</p>
                <div className="flex items-center gap-2 mt-3 text-xs text-ink-400">
                  <span className="font-medium text-ink-500">{article.source}</span>
                  <span aria-hidden="true">·</span>
                  <span>{new Date(article.published_at).toLocaleDateString()}</span>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
