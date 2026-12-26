import axios from 'axios';
import type {
  StockResponse,
  TickerListResponse,
  TickerSort,
  TickerSuggestion,
  MarketIndicesResponse,
} from '../types/api';
import { API_BASE_URL } from '../config';

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
});

// Turns any thrown value into a sentence a user can act on. A bare "Network
// Error" (the axios default when the backend is unreachable) tells the user
// nothing, so the API location is named explicitly.
export function describeApiError(error: unknown): string {
  if (axios.isAxiosError(error)) {
    if (error.code === 'ERR_CANCELED') {
      // Cancellation is expected (superseded request); callers ignore it.
      return 'Request cancelled.';
    }
    if (!error.response) {
      const where = API_BASE_URL || window.location.origin;
      return (
        `Cannot reach the NSEApp API at ${where}. ` +
        'Check that the backend is running and that the API base URL is configured.'
      );
    }
    if (error.response.status === 404) {
      return 'That ticker could not be found.';
    }
    return `The API responded with an error (${error.response.status}). Please try again.`;
  }
  return error instanceof Error ? error.message : 'Something went wrong.';
}

export function isCancel(error: unknown): boolean {
  return axios.isCancel(error) || (axios.isAxiosError(error) && error.code === 'ERR_CANCELED');
}

export async function getStock(ticker: string): Promise<StockResponse> {
  const response = await api.get<StockResponse>(`/api/stocks/${ticker}`);
  return response.data;
}

export async function searchTickers(
  query: string,
  signal?: AbortSignal,
): Promise<TickerSuggestion[]> {
  const response = await api.get<TickerSuggestion[]>('/api/tickers/search', {
    params: { q: query },
    signal,
  });
  return response.data;
}

export interface ListTickersParams {
  q?: string;
  sector?: string;
  sort?: TickerSort;
  page?: number;
  pageSize?: number;
  signal?: AbortSignal;
}

export async function listTickers({
  q,
  sector,
  sort = 'ticker',
  page = 1,
  pageSize = 20,
  signal,
}: ListTickersParams = {}): Promise<TickerListResponse> {
  const response = await api.get<TickerListResponse>('/api/tickers', {
    params: {
      q: q || undefined,
      sector: sector || undefined,
      sort,
      page,
      page_size: pageSize,
    },
    signal,
  });
  return response.data;
}

// Derives the sector list from the catalog (never a hardcoded frontend list) by
// paging through the catalog once and collecting the distinct sector values.
export async function listSectors(signal?: AbortSignal): Promise<string[]> {
  const sectors = new Set<string>();
  const pageSize = 200;
  let page = 1;
  let totalPages = 1;
  while (page <= totalPages) {
    const response = await listTickers({ page, pageSize, signal });
    response.items.forEach((item) => {
      if (item.sector) sectors.add(item.sector);
    });
    totalPages = response.total_pages;
    page += 1;
  }
  return Array.from(sectors).sort((a, b) => a.localeCompare(b));
}

export async function getHealth() {
  const response = await api.get('/health');
  return response.data;
}

export async function getMarketIndices(
  params: { signal?: AbortSignal } = {}
): Promise<MarketIndicesResponse> {
  const response = await api.get<MarketIndicesResponse>('/api/market/indices', {
    params,
  });
  return response.data;
}

export default api;
