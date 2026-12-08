import { svelte } from '@sveltejs/vite-plugin-svelte'
import { defineConfig } from 'vite'

// The backend (uvicorn projectblur.web.app:app) serves on 127.0.0.1:8000 in dev.
// Proxy API + health calls there so the Svelte dev server (npm run dev) can use
// same-origin relative paths, exactly like the packaged app will.
const BACKEND = 'http://127.0.0.1:8000'

// https://vite.dev/config/
export default defineConfig({
  plugins: [svelte()],
  server: {
    proxy: {
      '/api': { target: BACKEND, changeOrigin: true },
      '/health': { target: BACKEND, changeOrigin: true },
    },
  },
})
