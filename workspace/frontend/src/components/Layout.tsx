import { NavLink, Outlet, Link } from 'react-router-dom';
import { Search, BarChart3 } from 'lucide-react';
import { Logo } from './ui/Logo';

const navLinkClass = ({ isActive }: { isActive: boolean }) =>
  `px-3 py-2 text-sm font-medium rounded-lg transition-colors ${
    isActive
      ? 'bg-white/10 text-white'
      : 'text-slate-300 hover:text-white hover:bg-white/5'
  }`;

export function Layout() {
  return (
    <div className="min-h-screen bg-canvas text-ink-900 flex flex-col">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-[100] focus:bg-white focus:text-brand-700 focus:px-4 focus:py-2 focus:rounded-lg focus:shadow-[var(--shadow-lift)]"
      >
        Skip to content
      </a>

      <header className="bg-navy-900 border-b border-white/10 sticky top-0 z-40">
        <div className="max-w-7xl mx-auto px-4 sm:px-6">
          <div className="h-16 flex items-center justify-between gap-4">
            <div className="flex items-center gap-8 min-w-0">
              <Link to="/" className="shrink-0" aria-label="NSEApp home">
                <Logo light />
              </Link>
              <nav className="hidden md:flex items-center gap-1" aria-label="Primary">
                <NavLink to="/" end className={navLinkClass}>
                  Dashboard
                </NavLink>
                <NavLink to="/search" className={navLinkClass}>
                  Search
                </NavLink>
              </nav>
            </div>

            <div className="flex items-center gap-3">
              <div className="hidden sm:flex items-center gap-2 px-2.5 py-1 rounded-full bg-white/5 border border-white/10">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" aria-hidden="true" />
                <span className="text-[11px] font-medium tracking-wide text-slate-300 uppercase">Market data</span>
              </div>
              <Link
                to="/search"
                className="inline-flex items-center gap-2 px-3 py-2 text-sm font-medium text-slate-200 hover:text-white bg-white/5 hover:bg-white/10 border border-white/10 rounded-lg transition-colors"
              >
                <Search className="w-4 h-4" aria-hidden="true" />
                <span className="hidden sm:inline">Search tickers</span>
                <span className="sm:hidden">Search</span>
              </Link>
            </div>
          </div>
        </div>
      </header>

      <main id="main" className="flex-1">
        <Outlet />
      </main>

      <footer className="border-t border-border bg-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-5 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-sm text-ink-500">
            <BarChart3 className="w-4 h-4 text-ink-400" aria-hidden="true" />
            <span>NSEApp — Fundamental stock analysis for NSE-listed companies.</span>
          </div>
          <p className="text-xs text-ink-400">
            Data is for informational purposes only. Not investment advice.
          </p>
        </div>
      </footer>
    </div>
  );
}
