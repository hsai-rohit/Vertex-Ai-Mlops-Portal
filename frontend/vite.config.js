import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // Send every /api request to the FastAPI backend, so the browser
    // only talks to one server and we don't need CORS.
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
})
