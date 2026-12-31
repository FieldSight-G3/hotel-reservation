import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { createVuetify } from 'vuetify'
import { nextTick } from 'vue'

import App from '@/App.vue'
import { heroLogoVisible } from '@/composables/useHeroLogo'

let wrapper

async function mountApp() {
  const stub = { template: '<div />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: ['home', 'login', 'profile', 'manage-amenities', 'my-reservations'].map((name) => ({
      path: name === 'home' ? '/' : `/${name}`,
      name,
      component: stub,
    })),
  })
  await router.push('/')
  wrapper = mount(App, {
    global: {
      plugins: [
        createPinia(),
        router,
        [VueQueryPlugin, { queryClient: new QueryClient() }],
        createVuetify(),
      ],
    },
  })
}

describe('App banner', () => {
  beforeEach(() => (heroLogoVisible.value = false))
  afterEach(() => wrapper?.unmount())

  it('shows its logo, except while the home page logo is on screen', async () => {
    await mountApp()
    const logo = () => wrapper.find('[data-test="banner-logo"]')
    expect(logo().classes('logo-hidden')).toBe(false)

    heroLogoVisible.value = true
    await nextTick()
    expect(logo().classes('logo-hidden')).toBe(true)

    heroLogoVisible.value = false
    await nextTick()
    expect(logo().classes('logo-hidden')).toBe(false)
  })
})
