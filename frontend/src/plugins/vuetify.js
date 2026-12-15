/**
 * Vuetify setup: the app's component library and theme.
 *
 * Components are imported on demand by `vite-plugin-vuetify`, so only the
 * ones we use end up in the bundle.
 * @module plugins/vuetify
 */
import '@mdi/font/css/materialdesignicons.css'
import 'vuetify/styles'
import { createVuetify } from 'vuetify'

/**
 * Build the Vuetify instance.
 * @returns {import('vuetify').Vuetify} The plugin to pass to `app.use()`.
 */
export function makeVuetify() {
  return createVuetify({
    theme: {
      defaultTheme: 'willowDark',
      themes: {
        willowDark: {
          dark: true,
          colors: {
            // Willow brand: leaf green on green-tinted near-black, with warm sand
            // as the accent. Light accents on dark surfaces keep text readable
            // (primary on surface is about 10:1, well above WCAG AA).
            primary: '#8fd19e',
            secondary: '#e3c27a',
            background: '#0f1512',
            surface: '#17201b',
            'surface-variant': '#223029',
            'on-surface-variant': '#d7e5dc',
            error: '#f2b8b5',
            success: '#7fd4a8',
            warning: '#f5c983',
            info: '#9ccfe8',
          },
        },
      },
    },
    defaults: {
      VTextField: { variant: 'outlined', density: 'comfortable' },
      VSelect: { variant: 'outlined', density: 'comfortable' },
      VTextarea: { variant: 'outlined', density: 'comfortable' },
      VBtn: { rounded: 'lg' },
      VCard: { rounded: 'lg' },
    },
  })
}

export default makeVuetify()
