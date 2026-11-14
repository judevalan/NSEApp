import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { TickerSearchBox } from '../components/TickerSearchBox';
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

afterEach(cleanup);

describe('TickerSearchBox', () => {
  it('exposes the WAI-ARIA combobox pattern', async () => {
    const user = userEvent.setup();
    render(<TickerSearchBox onSubmit={vi.fn()} onSelectTicker={vi.fn()} />);

    const input = screen.getByRole('combobox');
    expect(input).toHaveAttribute('aria-controls');
    expect(input).toHaveAttribute('aria-autocomplete', 'list');
    expect(input).toHaveAttribute('aria-expanded', 'false');

    await user.type(input, 'SBIN');

    const option = await screen.findByRole('option');
    expect(input).toHaveAttribute('aria-expanded', 'true');
    expect(option).toHaveTextContent('SBIN');
  });

  it('navigates options with arrow keys and selects with Enter', async () => {
    const user = userEvent.setup();
    const onSelectTicker = vi.fn();
    render(<TickerSearchBox onSubmit={vi.fn()} onSelectTicker={onSelectTicker} />);

    const input = screen.getByRole('combobox');
    await user.type(input, 'SBIN');
    const option = await screen.findByRole('option');

    await user.keyboard('{ArrowDown}');
    expect(input).toHaveAttribute('aria-activedescendant', option.id);

    await user.keyboard('{Enter}');
    expect(onSelectTicker).toHaveBeenCalledWith('SBIN');
  });

  it('dismisses the list on Escape but keeps the typed text', async () => {
    const user = userEvent.setup();
    render(<TickerSearchBox onSubmit={vi.fn()} onSelectTicker={vi.fn()} />);

    const input = screen.getByRole('combobox');
    await user.type(input, 'SBI');
    await screen.findByRole('option');

    await user.keyboard('{Escape}');

    expect(screen.queryByRole('option')).toBeNull();
    expect(input).toHaveValue('SBI');
    expect(input).toHaveAttribute('aria-expanded', 'false');
  });

  it('submits a typed query when no suggestion is active', async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    render(<TickerSearchBox onSubmit={onSubmit} onSelectTicker={vi.fn()} />);

    const input = screen.getByRole('combobox');
    await user.type(input, 'SBIN');
    await user.keyboard('{Enter}');

    expect(onSubmit).toHaveBeenCalledWith('SBIN');
  });
});