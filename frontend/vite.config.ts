import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// In development the frontend reaches the Python backend via /api. start.ps1 sets
// PARLEY_BACKEND_PORT when it runs the backend on another port than 8000.
const backendPort = process.env.PARLEY_BACKEND_PORT ?? '8000'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': {
        target: `http://127.0.0.1:${backendPort}`,
        changeOrigin: true,
      },
    },
  },
})
