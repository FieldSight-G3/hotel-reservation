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
    // (keeps session and CSRF cookies simple). The Host header is kept as
    // localhost:5173, so the GitHub callback URL is
    // http://localhost:5173/api/accounts/github/login/callback/.
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
})
