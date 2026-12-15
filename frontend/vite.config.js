import { fileURLToPath, URL } from 'node:url'

import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import vueDevTools from 'vite-plugin-vue-devtools'
import vuetify from 'vite-plugin-vuetify'

// https://vite.dev/config/
export default defineConfig({
  plugins: [vue(), vuetify({ autoImport: true }), vueDevTools()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    // Proxy API calls to Django in development so the browser sees one origin
    // (keeps session and CSRF cookies simple). changeOrigin: false keeps the
    // Host header as localhost:5173, so Django builds OAuth callback URLs on
    // the Vite origin: http://localhost:5173/api/accounts/github/login/callback/.
    // Without it, GitHub sends the browser back to :8000 and the SPA 404s.
    proxy: {
      '/api': { target: 'http://localhost:8000', changeOrigin: false },
    },
  },
})
