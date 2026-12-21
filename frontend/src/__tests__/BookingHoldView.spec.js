import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { createVuetify } from 'vuetify'

import BookingHoldView from '@/views/BookingHoldView.vue'
import { json, mockApi } from './helpers'

function reservation(overrides = {}) {
  return {
    id: 42,
    room_type_id: 1,
    room_type_name: 'Garden Queen',
    room_number: '204',
    check_in: '2027-03-04',
    check_out: '2027-03-07',
    num_guests: 2,
    total_price: '360.00',
    status: 'held',
    hold_expires_at: new Date(Date.now() + 10 * 60_000).toISOString(),
    ...overrides,
  }
}

let wrapper
let queryClient

async function mountHold({ cached } = {}) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/book', name: 'booking', component: { template: '<div />' } },
      { path: '/book/hold/:id', name: 'booking-hold', component: BookingHoldView },
    ],
  })
  await router.push({ name: 'booking-hold', params: { id: '42' } })
  await router.isReady()
  queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  if (cached) queryClient.setQueryData(['hold', '42'], cached)
  wrapper = mount(BookingHoldView, {
    global: { plugins: [pinia, router, [VueQueryPlugin, { queryClient }], createVuetify()] },
  })
  await flushPromises()
  return { router }
}

describe('BookingHoldView', () => {
  afterEach(() => {
    wrapper?.unmount()
    queryClient?.clear()
    vi.unstubAllGlobals()
  })

  it('shows the time left on an active hold', async () => {
    mockApi({ 'GET /api/me/reservations/42/': () => json(200, reservation()) })
    await mountHold()
    expect(wrapper.find('[data-test="hold-active"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="countdown"]').text()).toMatch(/^(10:00|9:5\d)$/)
    expect(wrapper.text()).toContain('$360.00')
    expect(wrapper.find('[data-test="pay"]').attributes('disabled')).toBeDefined()
  })

  it('treats a hold past its expiry as ended, even before the server marks it', async () => {
    const past = new Date(Date.now() - 1000).toISOString()
    mockApi({
      'GET /api/me/reservations/42/': () => json(200, reservation({ hold_expires_at: past })),
    })
    await mountHold()
    expect(wrapper.find('[data-test="hold-expired"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="release-hold"]').exists()).toBe(false)
  })

  it('sends the guest back to pick a room with the same stay after an expiry', async () => {
    mockApi({
      'GET /api/me/reservations/42/': () => json(200, reservation({ status: 'expired' })),
    })
    const { router } = await mountHold()
    await wrapper.find('[data-test="book-again"]').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.name).toBe('booking')
    expect(router.currentRoute.value.query).toEqual({
      check_in: '2027-03-04',
      check_out: '2027-03-07',
      guests: '2',
      step: 'room',
    })
  })

  it('releases the hold and returns to the room step', async () => {
    const api = mockApi({
      'GET /api/me/reservations/42/': () => json(200, reservation()),
      'POST /api/reservations/42/cancel/': () =>
        json(200, { ...reservation({ status: 'cancelled' }), refund: '0.00' }),
    })
    const { router } = await mountHold()
    await wrapper.find('[data-test="release-hold"]').trigger('click')
    await flushPromises()
    expect(api).toHaveBeenCalledWith('/api/reservations/42/cancel/', expect.anything())
    expect(router.currentRoute.value.query.step).toBe('room')
  })

  it('keeps showing a hold it just created when reloading it fails', async () => {
    mockApi({
      'GET /api/me/reservations/42/': () => json(404, { error: { code: 'not_found' } }),
    })
    await mountHold({ cached: reservation() })
    expect(wrapper.find('[data-test="hold-active"]').exists()).toBe(true)
    expect(wrapper.text()).not.toContain("We couldn't find that hold.")
  })

  it('says when the hold does not exist', async () => {
    mockApi({
      'GET /api/me/reservations/42/': () => json(404, { error: { code: 'not_found' } }),
    })
    await mountHold()
    expect(wrapper.text()).toContain("We couldn't find that hold.")
  })
})
