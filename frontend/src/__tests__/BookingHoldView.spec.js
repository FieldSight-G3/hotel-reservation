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

// Stands in for the payment form, whose own tests cover Stripe.
const PaymentFormStub = {
  props: ['reservationId'],
  emits: ['paid'],
  template: '<button data-test="stub-pay" :data-id="reservationId" @click="$emit(\'paid\')" />',
}

async function mountHold({ cached, stubPayment = false } = {}) {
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
    global: {
      plugins: [pinia, router, [VueQueryPlugin, { queryClient }], createVuetify()],
      stubs: stubPayment ? { PaymentForm: PaymentFormStub } : {},
    },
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
    expect(wrapper.find('[data-test="payment-form"]').exists()).toBe(true)
  })

  it('pays for the hold and shows it booked once the webhook confirms it', async () => {
    const replies = [reservation(), reservation(), reservation({ status: 'confirmed' })]
    const api = mockApi({ 'GET /api/me/reservations/42/': () => json(200, replies.shift()) })
    await mountHold({ stubPayment: true })
    expect(wrapper.get('[data-test="stub-pay"]').attributes('data-id')).toBe('42')

    await wrapper.get('[data-test="stub-pay"]').trigger('click')
    await flushPromises()
    expect(wrapper.find('[data-test="hold-confirming"]').text()).toContain('Payment received')
    expect(wrapper.find('[data-test="release-hold"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="stub-pay"]').exists()).toBe(false)

    // The page reloads the hold every 2 seconds until the webhook has confirmed it.
    await vi.waitFor(() => expect(api).toHaveBeenCalledTimes(3), { timeout: 5000 })
    await flushPromises()
    expect(wrapper.find('[data-test="hold-confirmed"]').exists()).toBe(true)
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
