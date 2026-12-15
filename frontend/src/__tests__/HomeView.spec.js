import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { createMemoryHistory, createRouter } from 'vue-router'
import { createVuetify } from 'vuetify'

import HomeView from '@/views/HomeView.vue'

function mountWithQuery() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/book', name: 'booking', component: { template: '<div />' } }],
  })
  return mount(HomeView, {
    global: { plugins: [[VueQueryPlugin, { queryClient }], router, createVuetify()] },
  })
}

describe('HomeView', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('shows the API status from /api/health/', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(new Response(JSON.stringify({ status: 'ok' }), { status: 200 })),
    )
    const wrapper = mountWithQuery()
    await flushPromises()
    expect(wrapper.text()).toContain('API status: ok')
  })

  it('shows a friendly message when the API is down', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('', { status: 503 })))
    const wrapper = mountWithQuery()
    await flushPromises()
    expect(wrapper.text()).toContain('API unreachable')
  })
})
