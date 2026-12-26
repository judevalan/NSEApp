import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { LandingPage } from '../pages/LandingPage';
import {
  getMarketIndices,
  getStock,
  listTickers,
  listSectors,
  searchTickers,
} from '../services/api';

vi.mock('../services/api', () => ({
  searchTickers: vi.fn(),
  listTickers: vi.fn(),
  listSectors: vi.fn(),
  getStock: vi.fn(),
  getHealth: vi.fn(),
  getMarketIndices: vi.fn(),
  describeApiError: (error: unknown) =>
    error instanceof Error ? error.message : 'failure',
  isCancel: () => false,
  default: {},
}));

function renderPage(initialPath = '/') {
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <Routes>
        <Route path="/" element={<LandingPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  vi.mocked(searchTickers).mockResolvedValue([]);
  vi.mocked(listSectors).mockResolvedValue(['Finance', 'Technology']);
  vi.mocked(getMarketIndices).mockResolvedValue({
    indices: [
      {
        symbol: '^NSEI',
        name: 'NIFTY 50',
        value: 24512.3,
        previous_close: 24400,
        change: 112.3,
        change_pct: 0.46,
        currency: 'INR',
        as_of: '2026-12-12T10:00:00Z',
        source: 'yahoo_finance',
      },
    ],
    as_of: '2026-12-12T10:00:00Z',
    warnings: [],
  });
  vi.mocked(listTickers).mockResolvedValue({
    items: [
      { ticker: 'SBIN', company_name: 'State Bank of India', sector: 'Finance', exchange: 'NSE', source: 'catalog' },
      { ticker: 'TCS', company_name: 'Tata Consultancy Services', sector: 'Technology', exchange: 'NSE', source: 'catalog' },
    ],
    total: 2,
    page: 1,
    page_size: 20,
    total_pages: 1,
  });
  vi.mocked(getStock).mockResolvedValue({
    stock: { ticker: 'SBIN', company_name: 'State Bank of India', sector: 'Finance', market_cap: 500000, exchange: 'NSE', industry: 'Banking' },
    metrics: { pe_ratio: 12, pb_ratio: 1.5, price_to_cash_flow: 8, eps: 60, debt: null, timestamp: null, confidence: 0.9, missing_fields: [], source: 'yahoo_finance', dividend_yield: 0.02, beta: 1.1, return_on_equity: 0.15, profit_margin: 0.2, revenue_growth: 0.1 },
    valuation: { score: 'UNDERVALUED', reason: 'Trading below intrinsic value', confidence: 80, intrinsic_value: 700, intrinsic_low: 600, intrinsic_high: 800, upside_pct: 0.2, composite_score: 0.2, contributions: [], method_weights: {}, peer_percentiles: {}, data_coverage: 0.8, dcf_assumptions: null, undervalued_band: 0.3, overvalued_band: 0.7, score_basis: 'composite', peer_sample_size: 10 },
    news: [],
    data_freshness: { metrics_age_minutes: 5, news_age_minutes: null, cached: false },
    warnings: [],
  });
});

afterEach(cleanup);

describe('LandingPage', () => {
  it('renders the dashboard hero and market strip', async () => {
    renderPage('/');
    expect(screen.getByRole('heading', { name: /know what a stock is worth/i })).toBeInTheDocument();
    expect(screen.getByRole('combobox', { name: /search nse tickers/i })).toBeInTheDocument();
    expect(await screen.findByText('NIFTY 50')).toBeInTheDocument();
    expect(screen.getByText('Featured tickers')).toBeInTheDocument();
  });

  it('loads quick view when ticker is in the URL', async () => {
    renderPage('/?ticker=SBIN');
    expect(await screen.findByRole('heading', { name: 'State Bank of India' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /open full report/i })).toBeInTheDocument();
  });
});
