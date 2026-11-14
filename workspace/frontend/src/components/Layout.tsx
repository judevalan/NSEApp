import { Link, Outlet } from 'react-router-dom';

export function Layout() {
  return (
    <div className="min-h-screen bg-gray-50">
      <header className="bg-white border-b border-gray-200 sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 py-4 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-3">
            <span className="text-2xl font-bold text-gray-900">📊 NSEApp</span>
            <span className="hidden sm:inline text-sm text-gray-500">
              Real-time Stock Analysis
            </span>
          </Link>
          <Link
            to="/search"
            className="text-sm font-medium text-blue-600 hover:underline"
          >
            Search tickers
          </Link>
        </div>
      </header>
      <main className="max-w-7xl mx-auto px-4 py-6 pb-12">
        <Outlet />
      </main>
    </div>
  );
}
