import { Building2 } from 'lucide-react';
import { Highlight } from './Highlight';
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
    <ul className="border border-gray-200 rounded-lg divide-y divide-gray-100 bg-white">
      {items.map((item) => (
        <li key={`${item.ticker}-${item.exchange}`}>
          <button
            type="button"
            onClick={() => onSelect(item.ticker)}
            className="w-full text-left px-4 py-3 hover:bg-blue-50 focus:bg-blue-50 focus:outline-none flex items-center justify-between gap-4"
          >
            <span className="flex items-center gap-3 min-w-0">
              <span className="flex items-center justify-center w-9 h-9 rounded-lg bg-blue-100 text-blue-700 shrink-0">
                <Building2 className="w-4 h-4" />
              </span>
              <span className="min-w-0">
                <span className="block font-semibold text-gray-900">
                  <Highlight text={item.ticker} query={query} />
                </span>
                <span className="block text-sm text-gray-600 truncate">
                  <Highlight text={item.company_name} query={query} />
                </span>
              </span>
            </span>
            <span className="flex flex-col items-end shrink-0">
              {item.sector && (
                <span className="text-xs px-2 py-0.5 rounded-full bg-gray-100 text-gray-600">
                  {item.sector}
                </span>
              )}
              <span className="text-xs text-gray-400 mt-1">{item.exchange}</span>
            </span>
          </button>
        </li>
      ))}
    </ul>
  );
}
