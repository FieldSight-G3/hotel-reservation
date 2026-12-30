import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { createVuetify } from 'vuetify'

import RoomDetailView from '@/views/RoomDetailView.vue'
import { addDays, hotelToday } from '@/utils/format'
import { json, mockApi } from './helpers'

const CHECK_IN = addDays(hotelToday(), 10)
const CHECK_OUT = addDays(hotelToday(), 13)
const ROOM_TYPE = 'GET /api/room-types/1/'

const GARDEN_QUEEN = {
  id: 1,
  name: 'Garden Queen',
  description: 'A quiet room by the garden.',
  max_guests: 2,
  nightly_price: '120.00',
  amenities: ['Wi-Fi'],
}

let wrapper
let queryClient

async function mountRoom({ query = {} } = {}) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const stub = { template: '<div />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/rooms/:id', name: 'room-detail', component: RoomDetailView },
      { path: '/book', name: 'booking', component: stub },
      { path: '/login', name: 'login', component: stub },
    ],
  })
  await router.push({ name: 'room-detail', params: { id: '1' }, query })
  await router.isReady()
  // No `retry: false` here: the page's own query has to turn retries off.
  queryClient = new QueryClient()
  wrapper = mount(RoomDetailView, {
    global: { plugins: [pinia, router, [VueQueryPlugin, { queryClient }], createVuetify()] },
  })
  await flushPromises()
  return { router }
}

describe('RoomDetailView', () => {
  afterEach(() => {
    wrapper?.unmount()
    queryClient?.clear()
    vi.unstubAllGlobals()
  })

  it('shows the room without dates or sign-in', async () => {
    const api = mockApi({ [ROOM_TYPE]: () => json(200, GARDEN_QUEEN) })
    await mountRoom()
    expect(wrapper.find('h1').text()).toBe('Garden Queen')
    expect(wrapper.text()).toContain('A quiet room by the garden.')
    expect(wrapper.text()).toContain('Sleeps up to 2')
    expect(wrapper.text()).toContain('Wi-Fi')
    expect(wrapper.text()).toContain('$120.00 a night')
    expect(api).toHaveBeenCalledTimes(1)
  })

  it('says when the room does not exist', async () => {
    mockApi({
      [ROOM_TYPE]: () => json(404, { error: { code: 'not_found', message: 'Not found.' } }),
    })
    await mountRoom()
    expect(wrapper.find('[data-test="room-not-found"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="retry-room"]').exists()).toBe(false)
  })

  it('offers another try when loading fails', async () => {
    let calls = 0
    mockApi({
      [ROOM_TYPE]: () => (++calls === 1 ? json(500, {}) : json(200, GARDEN_QUEEN)),
    })
    await mountRoom()
    await wrapper.find('[data-test="retry-room"]').trigger('click')
    await flushPromises()
    expect(wrapper.find('h1').text()).toBe('Garden Queen')
  })

  it('shows the new room when the id changes', async () => {
    mockApi({
      [ROOM_TYPE]: () => json(200, GARDEN_QUEEN),
      'GET /api/room-types/2/': () => json(200, { ...GARDEN_QUEEN, id: 2, name: 'Willow Suite' }),
    })
    const { router } = await mountRoom()
    await router.push('/rooms/2')
    await flushPromises()
    expect(wrapper.find('h1').text()).toBe('Willow Suite')
  })

  it('goes back to the rooms with the stay and filters', async () => {
    mockApi({ [ROOM_TYPE]: () => json(200, GARDEN_QUEEN) })
    const query = { check_in: CHECK_IN, check_out: CHECK_OUT, guests: '2', amenity: 'Wi-Fi' }
    const { router } = await mountRoom({ query })
    const href = wrapper.find('[data-test="back-to-rooms"]').attributes('href')
    const target = router.resolve(href)
    expect(target.name).toBe('booking')
    expect(target.query).toEqual({ ...query, step: 'room' })
  })
})
