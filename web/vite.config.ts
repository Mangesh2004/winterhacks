import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// In development, /api is proxied to the local FastAPI server (backend/local_api.py).
// In production the app calls the API Gateway URL set in VITE_API_BASE.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: { '/api': 'http://localhost:8000' },
  },
})
