import { LayoutGrid } from 'lucide-react';

interface SectorBrowserProps {
  sectors: string[];
  onSelect: (sector: string) => void;
}

// Browse-by-sector entry point for users who do not yet know a ticker.
// Selecting a sector navigates to the results page filtered to that sector.
export function SectorBrowser({ sectors, onSelect }: SectorBrowserProps) {
  if (sectors.length === 0) return null;

  return (
    <section aria-labelledby="sector-browser-heading">
      <h2
        id="sector-browser-heading"
        className="text-lg font-semibold text-gray-900 mb-3 flex items-center gap-2"
      >
        <LayoutGrid className="w-5 h-5" />
        Browse by sector
      </h2>
      <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-3">
        {sectors.map((sector) => (
          <button
            key={sector}
            type="button"
            onClick={() => onSelect(sector)}
            className="px-4 py-3 rounded-lg border border-gray-200 bg-white text-sm font-medium text-gray-700 text-left hover:border-blue-400 hover:bg-blue-50 focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            {sector}
          </button>
        ))}
      </div>
    </section>
  );
}
