import { useId, useRef, useState } from 'react';
import { Clock, Loader2, Search, X } from 'lucide-react';
import { useTickerSearch } from '../hooks/useTickerSearch';
import { useRecentSearches } from '../hooks/useRecentSearches';
import { Highlight } from './Highlight';

type Option =
  | { kind: 'suggestion'; id: string; ticker: string; companyName: string; sector: string; exchange: string }
  | { kind: 'recent'; id: string; query: string };

interface TickerSearchBoxProps {
  initialValue?: string;
  onSubmit: (query: string) => void;
  onSelectTicker: (ticker: string) => void;
  placeholder?: string;
  autoFocus?: boolean;
}

// WAI-ARIA combobox: input (role=combobox) + listbox + options, with full
// keyboard navigation (Down/Up move, Enter selects, Escape dismisses).
export function TickerSearchBox({
  initialValue = '',
  onSubmit,
  onSelectTicker,
  placeholder = 'Search ticker or company (e.g. SBIN, Tata)',
  autoFocus = false,
}: TickerSearchBoxProps) {
  const [value, setValue] = useState(initialValue);
  const [open, setOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(-1);
  const { suggestions, loading } = useTickerSearch(value);
  const { recent, add, clear } = useRecentSearches();

  const listId = useId();
  const optionId = (index: number) => `${listId}-option-${index}`;
  const containerRef = useRef<HTMLDivElement>(null);

  const isQueryEmpty = value.trim().length === 0;
  const options: Option[] = isQueryEmpty
    ? recent.map((query, index) => ({ kind: 'recent', id: `recent-${index}`, query }))
    : suggestions.map((s, index) => ({
        kind: 'suggestion',
        id: `${s.ticker}-${index}`,
        ticker: s.ticker,
        companyName: s.company_name,
        sector: s.sector,
        exchange: s.exchange,
      }));

  const showList = open && options.length > 0;

  const closeList = () => {
    setOpen(false);
    setActiveIndex(-1);
  };

  const selectOption = (option: Option) => {
    if (option.kind === 'suggestion') {
      add(option.ticker);
      closeList();
      onSelectTicker(option.ticker);
    } else {
      setValue(option.query);
      closeList();
      onSubmit(option.query);
    }
  };

  const submit = () => {
    const trimmed = value.trim();
    if (!trimmed) return;
    add(trimmed);
    closeList();
    onSubmit(trimmed);
  };

  const handleKeyDown = (event: React.KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'ArrowDown') {
      event.preventDefault();
      setOpen(true);
      setActiveIndex((index) => (options.length ? Math.min(index + 1, options.length - 1) : -1));
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      setActiveIndex((index) => (index <= 0 ? -1 : index - 1));
    } else if (event.key === 'Enter') {
      event.preventDefault();
      if (activeIndex >= 0 && activeIndex < options.length) {
        selectOption(options[activeIndex]);
      } else {
        submit();
      }
    } else if (event.key === 'Escape') {
      // Dismiss the list but keep the typed text.
      closeList();
    }
  };

  return (
    <div
      ref={containerRef}
      className="relative"
      onBlur={(event) => {
        if (!containerRef.current?.contains(event.relatedTarget as Node)) {
          closeList();
        }
      }}
    >
      <div className="relative">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
        <input
          type="text"
          role="combobox"
          aria-expanded={showList}
          aria-controls={listId}
          aria-autocomplete="list"
          aria-activedescendant={activeIndex >= 0 ? optionId(activeIndex) : undefined}
          aria-label="Search NSE tickers"
          value={value}
          autoFocus={autoFocus}
          placeholder={placeholder}
          onChange={(event) => {
            setValue(event.target.value);
            setOpen(true);
            setActiveIndex(-1);
          }}
          onFocus={() => {
            setOpen(true);
            setActiveIndex(-1);
          }}
          onKeyDown={handleKeyDown}
          className="w-full pl-10 pr-24 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
        />
        <span className="absolute right-3 top-1/2 -translate-y-1/2 flex items-center gap-2">
          {loading && <Loader2 className="w-4 h-4 text-gray-400 animate-spin" aria-hidden />}
          {value && (
            <button
              type="button"
              aria-label="Clear search"
              onClick={() => {
                setValue('');
                setOpen(true);
                setActiveIndex(-1);
              }}
              className="text-gray-400 hover:text-gray-600"
            >
              <X className="w-4 h-4" />
            </button>
          )}
        </span>
      </div>

      {showList && (
        <div className="absolute top-full left-0 right-0 mt-1 bg-white border border-gray-200 rounded-lg shadow-lg z-20 overflow-hidden">
          {isQueryEmpty && (
            <div className="flex items-center justify-between px-4 py-2 border-b border-gray-100 text-xs text-gray-500">
              <span className="flex items-center gap-1">
                <Clock className="w-3 h-3" /> Recent searches
              </span>
              <button
                type="button"
                onClick={clear}
                className="text-blue-600 hover:underline"
              >
                Clear
              </button>
            </div>
          )}
          <ul id={listId} role="listbox" aria-label="Ticker suggestions" className="max-h-80 overflow-auto">
            {options.map((option, index) => (
              <li
                key={option.id}
                id={optionId(index)}
                role="option"
                aria-selected={index === activeIndex}
                onMouseDown={(event) => event.preventDefault()}
                onMouseEnter={() => setActiveIndex(index)}
                onClick={() => selectOption(option)}
                className={`px-4 py-2 cursor-pointer flex justify-between items-center gap-3 ${
                  index === activeIndex ? 'bg-blue-50' : 'hover:bg-gray-50'
                }`}
              >
                {option.kind === 'suggestion' ? (
                  <>
                    <span className="min-w-0">
                      <span className="block font-medium text-gray-900">
                        <Highlight text={option.ticker} query={value} />
                      </span>
                      <span className="block text-sm text-gray-500 truncate">
                        <Highlight text={option.companyName} query={value} />
                      </span>
                    </span>
                    <span className="text-xs text-gray-400 shrink-0">{option.exchange}</span>
                  </>
                ) : (
                  <span className="text-sm text-gray-700">{option.query}</span>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
