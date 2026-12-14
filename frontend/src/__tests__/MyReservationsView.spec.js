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
  status: 'confirmed'
}

function stubApi(reservations) {
  const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify(reservations), { status: 200 }))
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

async function mountAt(url) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/account/reservations', component: MyReservationsView }]
  })
  router.push(url)
  await router.isReady()
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const wrapper = mount(MyReservationsView, { global: { plugins: [router, [VueQueryPlugin, { queryClient }]] } })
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

  it('opens the past tab from the URL', async () => {
    const fetchMock = stubApi([])
    const wrapper = await mountAt('/account/reservations?tab=past')
    expect(fetchMock.mock.calls[0][0]).toBe('/api/me/reservations/?when=past')
    expect(wrapper.get('[aria-selected="true"]').text()).toBe('Past')
    expect(wrapper.text()).toContain('You have no past reservations.')
  })

  it('shows a friendly message when the reservations cannot load', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('', { status: 500 })))
    const wrapper = await mountAt('/account/reservations')
    expect(wrapper.get('[role="alert"]').text()).toBe("We couldn't load your reservations. Please try again.")
  })
})
