import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'

import ModifyReservationView from '@/views/ModifyReservationView.vue'

const reservation = {
  id: 7,
  room_type_id: 1,
  room_type_name: 'Deluxe King',
  check_in: '2027-01-05',
  check_out: '2027-01-08',
  num_guests: 2
}

function roomOption(id, name, maxGuests, newTotal, difference) {
  return {
    room_type_id: id,
    room_type_name: name,
    max_guests: maxGuests,
    available: newTotal !== null,
    new_total: newTotal,
    difference
  }
}

const options = [
  roomOption(1, 'Deluxe King', 2, '540.00', '0.00'),
  roomOption(2, 'Junior Suite', 3, '600.00', '60.00'),
  roomOption(3, 'Standard Queen', 2, '450.00', '-90.00'),
  roomOption(4, 'Penthouse', 4, null, null)
]

function stubApi() {
  const fetchMock = vi.fn((url) => {
    const body = url.includes('modify-options') ? options : reservation
    return Promise.resolve(new Response(JSON.stringify(body), { status: 200 }))
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

function optionRequests(fetchMock) {
  return fetchMock.mock.calls.map(([url]) => url).filter((url) => url.includes('modify-options'))
}

async function mountAt(url) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/account/reservations', component: { template: '<p>list</p>' } },
      { path: '/account/reservations/:id/modify', component: ModifyReservationView }
    ]
  })
  router.push(url)
  await router.isReady()
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const wrapper = mount(ModifyReservationView, { global: { plugins: [router, [VueQueryPlugin, { queryClient }]] } })
  await flushPromises()
  return { wrapper, router }
}

describe('ModifyReservationView', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('starts from the current stay and shows every room type with its price difference', async () => {
    const fetchMock = stubApi()
    const { wrapper } = await mountAt('/account/reservations/7/modify')
    expect(optionRequests(fetchMock)).toEqual([
      '/api/reservations/7/modify-options/?check_in=2027-01-05&check_out=2027-01-08&guests=2'
    ])
    const text = wrapper.text()
    expect(text).toContain('Current room')
    expect(text).toContain('No change in price')
    expect(text).toContain('You pay $60.00 more')
    expect(text).toContain('You get $90.00 back')
    expect(text).toContain('Not available for these dates')
  })

  it('keeps the new dates in the URL and checks availability again', async () => {
    const fetchMock = stubApi()
    const { wrapper, router } = await mountAt('/account/reservations/7/modify')
    await wrapper.findAll('input[type="date"]')[1].setValue('2027-01-10')
    await flushPromises()
    expect(router.currentRoute.value.query.check_out).toBe('2027-01-10')
    expect(optionRequests(fetchMock).at(-1)).toContain('check_out=2027-01-10')
  })

  it('asks for a later check-out instead of checking impossible dates', async () => {
    const fetchMock = stubApi()
    const { wrapper } = await mountAt('/account/reservations/7/modify?check_out=2027-01-04')
    expect(wrapper.get('[role="status"]').text()).toBe('Choose a check-out date after check-in.')
    expect(optionRequests(fetchMock)).toEqual([])
  })
})
