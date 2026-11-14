import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useSearchParams } from 'react-router-dom';
import { SearchPage } from '../pages/SearchPage';
import { listTickers, listSectors, searchTickers } from '../services/api';
import type { ListTickersParams } from '../services/api';
import type { TickerListResponse, TickerSuggestion } from '../types/api';

vi.mock('../services/api', () => ({
  searchTickers: vi.fn(),
  listTickers: vi.fn(),
  listSectors: vi.fn(),
  getStock: vi.fn(),
  getHealth: vi.fn(),
  describeApiError: (error: unknown) =>
    error instanceof Error ? error.message : 'failure',
  isCancel: () => false,
  default: {},
}));

function item(
  ticker: string,
  company: string,
  sector: string,
): TickerSuggestion {
  return { ticker, company_name: company, sector, exchange: 'NSE', source: 'catalog' };
}

const DEFAULT_ROWS = [
  item('HDFCBANK', 'HDFC Bank', 'Finance'),
  item('SBIN', 'State Bank of India', 'Finance'),
  item('TCS', 'Tata Consultancy Services', 'Technology'),
];

let rows: TickerSuggestion[] = DEFAULT_ROWS;

function buildList(params: ListTickersParams): TickerListResponse {
  const sector = params.sector ?? '';
  const q = params.q ?? '';
  const page = params.page ?? 1;
  const pageSize = params.pageSize ?? 20;
  const sectorRows = sector ? rows.filter((r) => r.sector === sector) : rows;
  const queryRows = q
    ? sectorRows.filter((r) =>
        `${r.ticker} ${r.company_name}`.toUpperCase().includes(q.toUpperCase()),
      )
    : sectorRows;
  const start = (page - 1) * pageSize;
  return {
    items: queryRows.slice(start, start + pageSize),
    total: queryRows.length,
    page,
    page_size: pageSize,
    total_pages: Math.max(1, Math.ceil(queryRows.length / pageSize)),
  };
}

function UrlProbe() {
  const [params] = useSearchParams();
  return <div data-testid="url">{params.toString()}</div>;
}

// `Highlight` wraps matched text in <mark>, so findByText fails for tickers
// whose text is split across elements; match on full textContent instead.
function getTickerCell(ticker: string) {
  return screen.getByText((_, node) => {
    const element = node as HTMLElement | null;
    return (
      element !== null &&
      element.tagName === 'SPAN' &&
      element.textContent === ticker
    );
  });
}

function renderPage(initialPath = '/search') {
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <Routes>
        <Route
          path="/search"
          element={
            <>
              <UrlProbe />
              <SearchPage />
            </>
          }
        />
      </Routes>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  rows = [...DEFAULT_ROWS];
  vi.mocked(searchTickers).mockReset();
  vi.mocked(searchTickers).mockResolvedValue([]);
  vi.mocked(listSectors).mockReset();
  vi.mocked(listSectors).mockResolvedValue(['Finance', 'Technology', 'Energy']);
  vi.mocked(listTickers).mockReset();
  vi.mocked(listTickers).mockImplementation((params = {}) => Promise.resolve(buildList(params)));
});

afterEach(cleanup);

describe('SearchPage', () => {
  it('renders from the URL parameters', async () => {
    renderPage('/search?q=bank&sector=Finance&sort=ticker&page=1');

    await waitFor(() => expect(getTickerCell('HDFCBANK')).toBeInTheDocument());
    expect(screen.getByText('2 results')).toBeInTheDocument();
    expect(vi.mocked(listTickers)).toHaveBeenCalledWith(
      expect.objectContaining({ q: 'bank', sector: 'Finance', sort: 'ticker', page: 1 }),
    );
  });

  it('updates the URL and refetches when the sector filter changes', async () => {
    const user = userEvent.setup();
    renderPage('/search?sector=Finance&sort=ticker&page=1');
    await waitFor(() => expect(getTickerCell('HDFCBANK')).toBeInTheDocument());

    vi.mocked(listTickers).mockClear();
    await user.selectOptions(screen.getByLabelText(/Sector/), 'Technology');

    await waitFor(() => {
      expect(screen.getByTestId('url')).toHaveTextContent('sector=Technology');
    });
    expect(vi.mocked(listTickers)).toHaveBeenCalledWith(
      expect.objectContaining({ sector: 'Technology', page: 1 }),
    );
    await waitFor(() => expect(getTickerCell('TCS')).toBeInTheDocument());
  });

  it('updates the URL and refetches when the sort order changes', async () => {
    const user = userEvent.setup();
    renderPage('/search');
    await screen.findByText('HDFCBANK');

    await user.selectOptions(screen.getByLabelText(/Sort by/), 'ticker');
    await waitFor(() => {
      expect(screen.getByTestId('url')).toHaveTextContent('sort=ticker');
    });
  });

  it('paginates and reflects the page in the URL', async () => {
    rows = Array.from({ length: 40 }, (_, index) =>
      item(`TICK${String(index + 1).padStart(2, '0')}`, `Company ${index + 1}`, 'Finance'),
    );
    const user = userEvent.setup();
    renderPage('/search?sector=Finance&sort=ticker&page=1');

    await waitFor(() => expect(getTickerCell('TICK01')).toBeInTheDocument());
    expect(screen.getByText('Page 1 of 2')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Next/ }));
    await waitFor(() => {
      expect(screen.getByTestId('url')).toHaveTextContent('page=2');
    });
    expect(screen.getByText('Page 2 of 2')).toBeInTheDocument();
  });

  it('shows a loading state while the request is in flight', () => {
    vi.mocked(listTickers).mockImplementation(
      () => new Promise(() => undefined) as Promise<TickerListResponse>,
    );
    renderPage('/search');
    expect(screen.getByRole('status')).toBeInTheDocument();
  });

  it('shows an empty state with guidance when there are no results', async () => {
    rows = [];
    renderPage('/search?q=nothing');
    await screen.findByText('No tickers found');
  });

  it('shows an error state with a working retry action', async () => {
    const user = userEvent.setup();
    vi.mocked(listTickers)
      .mockRejectedValueOnce(new Error('boom'))
      .mockImplementation((params = {}) => Promise.resolve(buildList(params)));

    renderPage('/search');
    expect(await screen.findByText('Could not load results')).toBeInTheDocument();
    expect(screen.getByText('boom')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Retry/ }));
    expect(await screen.findByText('HDFCBANK')).toBeInTheDocument();
    expect(screen.queryByText('Could not load results')).toBeNull();
  });

  it('never renders a failed request as an empty result', async () => {
    vi.mocked(listTickers).mockRejectedValueOnce(new Error('boom'));
    renderPage('/search');
    expect(await screen.findByText('Could not load results')).toBeInTheDocument();
    expect(screen.queryByText('No tickers found')).toBeNull();
  });
});