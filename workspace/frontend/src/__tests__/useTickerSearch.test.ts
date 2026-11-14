import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, renderHook } from '@testing-library/react';
import { useTickerSearch } from '../hooks/useTickerSearch';
import { searchTickers } from '../services/api';
import type { TickerSuggestion } from '../types/api';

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

const SBIN: TickerSuggestion = {
  ticker: 'SBIN',
  company_name: 'State Bank of India',
  sector: 'Finance',
  exchange: 'NSE',
  source: 'catalog',
};

beforeEach(() => {
  vi.mocked(searchTickers).mockReset();
  vi.mocked(searchTickers).mockResolvedValue([SBIN]);
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

describe('useTickerSearch', () => {
  it('does not call the API for an empty query', () => {
    const { result } = renderHook(() => useTickerSearch('   '));
    expect(searchTickers).not.toHaveBeenCalled();
    expect(result.current.suggestions).toEqual([]);
    expect(result.current.loading).toBe(false);
  });

  it('debounces input and only requests the latest query', async () => {
    vi.useFakeTimers();
    const { rerender, result } = renderHook(
      ({ query }: { query: string }) => useTickerSearch(query),
      { initialProps: { query: '' } },
    );

    rerender({ query: 'S' });
    rerender({ query: 'SB' });
    rerender({ query: 'SBI' });

    await act(async () => {
      await vi.advanceTimersByTimeAsync(250);
    });

    expect(searchTickers).toHaveBeenCalledTimes(1);
    expect(searchTickers).toHaveBeenCalledWith('SBI', expect.any(AbortSignal));
    expect(result.current.suggestions).toEqual([SBIN]);
  });

  it('does not fire a request before the debounce window elapses', async () => {
    vi.useFakeTimers();
    renderHook(() => useTickerSearch('SBIN'));

    await act(async () => {
      await vi.advanceTimersByTimeAsync(100);
    });
    expect(searchTickers).not.toHaveBeenCalled();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(200);
    });
    expect(searchTickers).toHaveBeenCalledTimes(1);
  });

  it('aborts the in-flight request when input changes', async () => {
    vi.useFakeTimers();
    const { rerender } = renderHook(
      ({ query }: { query: string }) => useTickerSearch(query),
      { initialProps: { query: 'AA' } },
    );

    await act(async () => {
      await vi.advanceTimersByTimeAsync(250);
    });
    const firstSignal = vi.mocked(searchTickers).mock.calls[0][1];
    expect(firstSignal?.aborted).toBe(false);

    rerender({ query: 'AAB' });
    expect(firstSignal?.aborted).toBe(true);
  });
});