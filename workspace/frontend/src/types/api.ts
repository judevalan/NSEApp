// API Types for NSEApp

export interface StockData {
  ticker: string;
  company_name: string;
  sector: string;
  market_cap: number;
  exchange: string;
  industry: string | null;
}

export interface MetricsData {
  pe_ratio: number | null;
  pb_ratio: number | null;
  price_to_cash_flow: number | null;
  eps: number | null;
  debt: string | null;
  timestamp: string | null;
  confidence: number | null;
  missing_fields: string[];
  source: string;
  dividend_yield: number | null;
  beta: number | null;
  return_on_equity: number | null;
  profit_margin: number | null;
  revenue_growth: number | null;
}

// One signal's contribution to the composite score.
//
// `available: false` is the important case, not the exceptional one: it means
// the signal abstained for want of evidence. Rendering an abstention as though it
// were a zero contribution is how a partial assessment gets read as a verdict.
export interface Contribution {
  name: string;
  raw_value: number | null;
  score: number | null;
  base_weight: number | null;
  available: boolean;
  effective_weight: number | null;
  weighted_contribution: number | null;
  reason: string | null;
}

export interface PeerPercentile {
  percentile: number | null;
  sample_size: number;
}

// The rates a DCF was computed from, or the reason there was none. A per-share
// value with no visible discount rate is a number the reader has to trust
// blindly, so the assumptions travel with the value.
export interface DcfAssumptions {
  discount_rate: number | null;
  high_growth_rate: number | null;
  terminal_growth_rate: number | null;
  projection_horizon: number | null;
  reason: string | null;
}

// Every numeric field is nullable and every unavailable one arrives as null.
// `null` means "the evidence does not support this", which is not the same
// claim as zero — and for a valuation, not the same claim at all.
export interface ValuationData {
  score: string | null;
  reason: string | null;
  confidence: number | null;
  intrinsic_value: number | null;
  intrinsic_low: number | null;
  intrinsic_high: number | null;
  upside_pct: number | null;
  composite_score: number | null;
  contributions: Contribution[];
  method_weights: Record<string, number>;
  peer_percentiles: Record<string, PeerPercentile>;
  data_coverage: number | null;
  dcf_assumptions: DcfAssumptions | null;
  undervalued_band: number | null;
  overvalued_band: number | null;
  score_basis: string | null;
  peer_sample_size: number | null;
}

export interface NewsArticle {
  headline: string;
  summary: string;
  source: string;
  published_at: string;
  url?: string;
}

export interface DataFreshness {
  metrics_age_minutes: number | null;
  news_age_minutes: number | null;
  cached: boolean;
}

export interface StockResponse {
  stock: StockData;
  metrics: MetricsData | null;
  valuation: ValuationData | null;
  news: NewsArticle[] | null;
  data_freshness: DataFreshness | null;
  warnings: string[];
}

export interface TickerSuggestion {
  ticker: string;
  company_name: string;
  sector: string;
  exchange: string;
  source: string;
}

export interface TickerListResponse {
  items: TickerSuggestion[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface MarketIndex {
  symbol: string;
  name: string;
  value: number | null;
  previous_close: number | null;
  change: number | null;
  change_pct: number | null;
  currency: string;
  as_of: string | null;
  source: string;
}

export interface MarketIndicesResponse {
  indices: MarketIndex[];
  as_of: string | null;
  warnings: string[];
}

export type TickerSort = 'ticker' | 'relevance';

export type ValuationScore = 'UNDERVALUED' | 'FAIRLY_VALUED' | 'OVERVALUED' | null;

export interface ConfidenceLevel {
  label: string;
  color: string;
  bgColor: string;
}