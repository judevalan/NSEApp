import { defineConfig } from 'vitest/config'

// Standalone Vitest config. Kept separate from vite.config.ts to avoid the
// dual-vite type clash: vitest ships its own (rolldown) vite, so sharing the
// app's plugins here produces incompatible `Plugin` types under `tsc -b`.
export default defineConfig({
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    css: false,
  },
})