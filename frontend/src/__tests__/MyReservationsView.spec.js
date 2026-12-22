import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'

import MyReservationsView from '@/views/MyReservationsView.vue'

const upcomingStay = {
  id: 1,
  room_type_name: 'Deluxe King',
  room_number: '204',
  check_in: '2027-01-05',
  check_out: '2027-01-08',
  num_guests: 2,
  total_price: '540.00',
  status: 'confirmed',
}

function stubApi(reservations) {
  const fetchMock = vi.fn(() => Promise.resolve(jsonResponse(reservations)))
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

function jsonResponse(body, status = 200) {
  return new Response(JSON.stringify(body), { status })
}

async function mountAt(url, mountOptions = {}) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/account/reservations', component: MyReservationsView }],
  })
  router.push(url)
  await router.isReady()
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const plugins = [router, [VueQueryPlugin, { queryClient }]]
  const wrapper = mount(MyReservationsView, { global: { plugins }, ...mountOptions })
  await flushPromises()
  return wrapper
}

describe('MyReservationsView', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('shows upcoming reservations by default', async () => {
    const fetchMock = stubApi([upcomingStay])
    const wrapper = await mountAt('/account/reservations')
    expect(fetchMock.mock.calls[0][0]).toBe('/api/me/reservations/?when=upcoming')
    expect(wrapper.text()).toContain('Deluxe King')
    expect(wrapper.text()).toContain('Jan 5, 2027 to Jan 8, 2027 (3 nights)')
    expect(wrapper.text()).toContain('Room 204, 2 guests')
    expect(wrapper.text()).toContain('Total $540.00')
    expect(wrapper.text()).toContain('Confirmed')
  })

  it('is a labelled section, leaving the main landmark to the app layout', async () => {
    stubApi([])
    const wrapper = await mountAt('/account/reservations')
    expect(wrapper.find('main').exists()).toBe(false)
    const section = wrapper.get('section[aria-labelledby="my-reservations-title"]')
    expect(section.get('#my-reservations-title').text()).toBe('My reservations')
  })

  it('opens the past tab from the URL', async () => {
    const fetchMock = stubApi([])
    const wrapper = await mountAt('/account/reservations?tab=past')
    expect(fetchMock.mock.calls[0][0]).toBe('/api/me/reservations/?when=past')
    expect(wrapper.get('[aria-pressed="true"]').text()).toBe('Past')
    expect(wrapper.get('[aria-pressed="false"]').text()).toBe('Upcoming')
    expect(wrapper.find('[role="tab"]').exists()).toBe(false)
    expect(wrapper.text()).toContain('You have no past reservations.')
  })

  it.each([
    ['540.00', '$540.00 will be refunded to your card.'],
    ['0.00', "There's nothing to refund."],
  ])('confirms a cancellation refunding %s and moves focus to it', async (refund, message) => {
    const cancellableStay = { ...upcomingStay, can_cancel: true, refund_if_cancelled: refund }
    let upcoming = [cancellableStay]
    vi.stubGlobal(
      'fetch',
      vi.fn((url, init) => {
        if (init?.method !== 'POST') return Promise.resolve(jsonResponse(upcoming))
        upcoming = []
        return Promise.resolve(jsonResponse({ ...cancellableStay, status: 'cancelled', refund }))
      }),
    )
    const wrapper = await mountAt('/account/reservations', { attachTo: document.body })
    await wrapper.get('button.cancel').trigger('click')
    await wrapper.get('[role="dialog"] button.danger').trigger('click')
    await flushPromises()
    const status = wrapper.get('[role="status"]')
    expect(status.text()).toBe(
      `Your Deluxe King reservation for Jan 5, 2027 to Jan 8, 2027 has been cancelled. ${message}`,
    )
    expect(document.activeElement).toBe(status.element)
    expect(wrapper.text()).toContain('You have no upcoming reservations.')
    wrapper.unmount()
  })

  it('switches to the past reservations with a toggle button', async () => {
    const fetchMock = stubApi([])
    const wrapper = await mountAt('/account/reservations')
    const past = wrapper.findAll('[role="group"] button').find((button) => button.text() === 'Past')
    await past.trigger('click')
    await flushPromises()
    expect(fetchMock.mock.calls.at(-1)[0]).toBe('/api/me/reservations/?when=past')
    expect(past.attributes('aria-pressed')).toBe('true')
    expect(wrapper.text()).toContain('You have no past reservations.')
  })

  it('shows a friendly message when the reservations cannot load', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('', { status: 500 })))
    const wrapper = await mountAt('/account/reservations')
    expect(wrapper.get('[role="alert"]').text()).toBe(
      "We couldn't load your reservations. Please try again.",
    )
  })
})
