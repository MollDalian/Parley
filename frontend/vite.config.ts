import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// In development the frontend reaches the Python backend on port 8000 via /api.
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
