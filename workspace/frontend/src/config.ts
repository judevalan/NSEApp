// Resolves the backend API base URL at startup.
//
// Precedence:
//   1. runtime override  -> window.__NSEAPP_CONFIG__.apiBaseUrl (public/config.js)
//   2. build-time value   -> import.meta.env.VITE_API_BASE_URL
//   3. default            -> "" (same-origin: the API also serves this SPA)
//
// Same-origin is the deployment default, so the app talks to `/api/...` and the
// dev server proxies those calls to the backend (see vite.config.ts).

export interface RuntimeConfig {
  apiBaseUrl?: string;
}

declare global {
  interface Window {
    __NSEAPP_CONFIG__?: RuntimeConfig;
  }
}

export function resolveApiBaseUrl(): string {
  const runtime = window.__NSEAPP_CONFIG__?.apiBaseUrl;
  if (typeof runtime === 'string') return runtime;

  const fromEnv = import.meta.env.VITE_API_BASE_URL;
  if (typeof fromEnv === 'string') return fromEnv;

  return '';
}

export const API_BASE_URL = resolveApiBaseUrl();
