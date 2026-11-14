import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { TrendingUp } from 'lucide-react';
import { TickerSearchBox } from '../components/TickerSearchBox';
import { SectorBrowser } from '../components/SectorBrowser';
import { TickerResultList } from '../components/TickerResultList';
import { useSectors } from '../hooks/useSectors';
import { searchTickers } from '../services/api';
import type { TickerSuggestion } from '../types/api';

export function LandingPage() {
  const navigate = useNavigate();
  const sectors = useSectors();
  const [popular, setPopular] = useState<TickerSuggestion[]>([]);

  useEffect(() => {
    const controller = new AbortController();
    searchTickers('', controller.signal)
      .then(setPopular)
      .catch(() => setPopular([]));
    return () => controller.abort();
  }, []);

  return (
    <div className="space-y-10">
      <section className="text-center py-6">
        <h1 className="text-3xl md:text-4xl font-bold text-gray-900">
          Find undervalued NSE stocks
        </h1>
        <p className="text-gray-500 mt-2">
          Search 200+ NSE tickers by symbol or company name, or browse by sector.
        </p>
        <div className="max-w-xl mx-auto mt-6 text-left">
          <TickerSearchBox
            onSubmit={(query) => navigate(`/search?q=${encodeURIComponent(query)}`)}
            onSelectTicker={(ticker) => navigate(`/stock/${ticker}`)}
            autoFocus
          />
        </div>
      </section>

      {popular.length > 0 && (
        <section aria-labelledby="popular-heading">
          <h2
            id="popular-heading"
            className="text-lg font-semibold text-gray-900 mb-3 flex items-center gap-2"
          >
            <TrendingUp className="w-5 h-5" />
            Popular tickers
          </h2>
          <TickerResultList
            items={popular}
            onSelect={(ticker) => navigate(`/stock/${ticker}`)}
          />
        </section>
      )}

      <SectorBrowser
        sectors={sectors}
        onSelect={(sector) => navigate(`/search?sector=${encodeURIComponent(sector)}`)}
      />
    </div>
  );
}
