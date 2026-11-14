import { useEffect, useState } from 'react';
import { listSectors } from '../services/api';

// Sector options are derived from the catalog, never hardcoded in the client.
export function useSectors(): string[] {
  const [sectors, setSectors] = useState<string[]>([]);

  useEffect(() => {
    const controller = new AbortController();
    listSectors(controller.signal)
      .then(setSectors)
      .catch(() => setSectors([]));
    return () => controller.abort();
  }, []);

  return sectors;
}
