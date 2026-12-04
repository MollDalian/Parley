import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// De frontend praat in dev via /api met de Python-backend op poort 8000.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
})
