import { readFileSync } from 'node:fs';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes('node_modules')) {
            if (id.includes('leaflet')) return 'maps';
            if (/recharts|d3-|victory-vendor/.test(id)) return 'charts';
            if (id.includes('framer-motion')) return 'motion';
            if (/node_modules\/(react|react-dom|scheduler)\//.test(id)) return 'react';
          }
        },
      },
    },
  },
  server: {
    https:
      process.env.EV_TLS_CERT && process.env.EV_TLS_KEY
        ? { cert: readFileSync(process.env.EV_TLS_CERT), key: readFileSync(process.env.EV_TLS_KEY) }
        : undefined,
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: false,
      },
      '/ws': {
        target: 'ws://127.0.0.1:8000',
        ws: true,
        changeOrigin: false,
      },
    },
  },
});
