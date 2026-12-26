import { ArrowUpRight } from 'lucide-react';
import { Highlight } from './Highlight';
import { Monogram } from './ui';
import type { TickerSuggestion } from '../types/api';

interface TickerResultListProps {
  items: TickerSuggestion[];
  query?: string;
  onSelect: (ticker: string) => void;
}

// Rich result rows: ticker, company name (with matched substring highlighted),
// sector, and exchange. Activating a row opens the ticker detail view.
export function TickerResultList({ items, query, onSelect }: TickerResultListProps) {
  return (
    <ul className="bg-white border border-border rounded-xl divide-y divide-border shadow-[var(--shadow-card)] overflow-hidden">
      {items.map((item) => (
        <li key={`${item.ticker}-${item.exchange}`}>
          <button
            type="button"
            onClick={() => onSelect(item.ticker)}
            className="w-full text-left px-4 sm:px-5 py-4 hover:bg-gray-50 focus:bg-gray-50 focus:outline-none flex items-center justify-between gap-4 transition-colors group"
          >
            <span className="flex items-center gap-4 min-w-0">
              <Monogram text={item.ticker} size="md" />
              <span className="min-w-0">
                <span className="block font-semibold text-ink-900 text-sm">
                  <Highlight text={item.ticker} query={query} />
                </span>
                <span className="block text-sm text-ink-500 truncate mt-0.5">
                  <Highlight text={item.company_name} query={query} />
                </span>
              </span>
            </span>
            <span className="flex items-center gap-3 shrink-0">
              <span className="hidden sm:flex flex-col items-end">
                {item.sector && (
                  <span className="text-[11px] font-medium px-2 py-1 rounded-full bg-gray-100 text-ink-600 border border-gray-200">
                    {item.sector}
                  </span>
                )}
                <span className="text-[11px] text-ink-400 mt-1">{item.exchange}</span>
              </span>
              <ArrowUpRight className="w-4 h-4 text-ink-400 group-hover:text-brand-600 transition-colors" aria-hidden="true" />
            </span>
          </button>
        </li>
      ))}
    </ul>
  );
}
