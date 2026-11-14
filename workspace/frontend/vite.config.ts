import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The SPA defaults to same-origin API calls (see src/config.ts). In dev the
// backend runs separately on :8000, so proxy the API and health routes there.
// Reference: openspec/changes/deploy-webapp/specs/web-ui-delivery/spec.md
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': { target: 'http://localhost:8000', changeOrigin: true },
      '/health': { target: 'http://localhost:8000', changeOrigin: true },
    },
  },
})
