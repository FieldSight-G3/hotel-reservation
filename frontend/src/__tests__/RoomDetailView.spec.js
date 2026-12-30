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

const STAY = { check_in: CHECK_IN, check_out: CHECK_OUT, guests: '2' }
const LATER_CHECK_OUT = addDays(hotelToday(), 14)
const availability = (guests = 2, checkOut = CHECK_OUT) =>
  `GET /api/availability/?check_in=${CHECK_IN}&check_out=${checkOut}&guests=${guests}`
const AVAILABILITY = availability()

const OPTION = {
  room_type_id: 1,
  room_type_name: 'Garden Queen',
  description: 'A quiet room by the garden.',
  max_guests: 2,
  nightly_price: '120.00',
  amenities: ['Wi-Fi'],
  available: true,
  total: '360.00',
}
const BOOKED = { ...OPTION, available: false, total: null }

/** Mock the room type, and an availability answer for the two-guest stay. */
function mockStay(options = [OPTION], url = AVAILABILITY) {
  return mockApi({
    [ROOM_TYPE]: () => json(200, GARDEN_QUEEN),
    [url]: () => json(200, options),
  })
}

let wrapper
let queryClient

async function mountRoom({ query = {}, retry, from } = {}) {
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
  // The page the guest came from, to check what the back button reaches.
  if (from) await router.push(from)
  await router.push({ name: 'room-detail', params: { id: '1' }, query })
  await router.isReady()
  // Retries stay on by default: the room type query has to turn them off itself.
  queryClient = new QueryClient(
    retry === undefined ? undefined : { defaultOptions: { queries: { retry } } },
  )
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
    mockStay()
    const query = { ...STAY, amenity: 'Wi-Fi' }
    const { router } = await mountRoom({ query })
    const href = wrapper.find('[data-test="back-to-rooms"]').attributes('href')
    const target = router.resolve(href)
    expect(target.name).toBe('booking')
    expect(target.query).toEqual({ ...query, step: 'room' })
  })

  describe('checking a stay', () => {
    const find = (name) => wrapper.find(`[data-test="${name}"]`)

    it('checks the stay from the form', async () => {
      mockStay()
      const { router } = await mountRoom()
      expect(find('stay-available').exists()).toBe(false)
      await wrapper.find('[data-test="check-in"] input').setValue(CHECK_IN)
      await wrapper.find('[data-test="check-out"] input').setValue(CHECK_OUT)
      wrapper.findComponent({ name: 'VSelect' }).vm.$emit('update:modelValue', 2)
      await wrapper.find('form').trigger('submit')
      await flushPromises()
      expect(router.currentRoute.value.query).toEqual(STAY)
      expect(find('stay-available').text()).toContain('$360.00')
      expect(find('stay-available').text()).toContain('3 nights')
      expect(wrapper.find('[role="status"]').text()).toContain('$360.00')
    })

    it('books the room, going to review', async () => {
      mockStay()
      const query = { ...STAY, amenity: 'Wi-Fi' }
      const { router } = await mountRoom({ query })
      await find('book-room').trigger('click')
      await flushPromises()
      expect(router.currentRoute.value.name).toBe('booking')
      expect(router.currentRoute.value.query).toEqual({
        ...query,
        amenity: ['Wi-Fi'],
        room_type: '1',
        step: 'review',
      })
    })

    it('says when it’s fully booked', async () => {
      mockStay([BOOKED])
      const { router } = await mountRoom({ query: STAY })
      expect(find('stay-unavailable').text()).toContain('Fully booked for these dates')
      expect(find('book-room').exists()).toBe(false)
      expect(wrapper.find('[role="status"] [role="alert"]').exists()).toBe(false)
      const target = router.resolve(find('other-rooms').attributes('href'))
      expect(target.name).toBe('booking')
      expect(target.query).toEqual({ ...STAY, step: 'room' })
    })

    it('says when it’s too small', async () => {
      mockStay([BOOKED], availability(3))
      await mountRoom({ query: { ...STAY, guests: '3' } })
      expect(find('stay-unavailable').text()).toContain('Sleeps at most 2 guests')
    })

    it.each([
      ['past', addDays(hotelToday(), -1), 'Check-in must be today or later.'],
      ['malformed', 'soon', 'Choose a check-in date.'],
      ['impossible', '2027-13-45', 'Choose a check-in date.'],
    ])('keeps a check-in out: %s', async (_, checkIn, message) => {
      const api = mockStay()
      await mountRoom({ query: { ...STAY, check_in: checkIn } })
      expect(wrapper.text()).toContain(message)
      expect(api).toHaveBeenCalledTimes(1)
    })

    it('offers another try when the check fails', async () => {
      let calls = 0
      mockApi({
        [ROOM_TYPE]: () => json(200, GARDEN_QUEEN),
        [AVAILABILITY]: () => (++calls === 1 ? json(500, {}) : json(200, [OPTION])),
      })
      await mountRoom({ query: STAY, retry: false })
      expect(find('stay-available').exists()).toBe(false)
      await find('retry-stay').trigger('click')
      await flushPromises()
      expect(find('stay-available').exists()).toBe(true)
    })

    it('drops “Available” when a later check fails', async () => {
      let calls = 0
      mockApi({
        [ROOM_TYPE]: () => json(200, GARDEN_QUEEN),
        [AVAILABILITY]: () => (++calls === 1 ? json(200, [OPTION]) : json(500, {})),
      })
      await mountRoom({ query: STAY, retry: false })
      expect(find('stay-available').exists()).toBe(true)
      await queryClient.refetchQueries({ queryKey: ['availability'] })
      await flushPromises()
      expect(find('stay-available').exists()).toBe(false)
      expect(find('retry-stay').exists()).toBe(true)
    })

    it('says when the room is no longer offered', async () => {
      mockStay([])
      await mountRoom({ query: STAY })
      expect(find('stay-unavailable').text()).toContain('This room is no longer offered')
      expect(find('book-room').exists()).toBe(false)
    })

    it('shows the latest nightly price', async () => {
      mockStay([{ ...OPTION, nightly_price: '130.00', total: '390.00' }])
      await mountRoom({ query: STAY })
      expect(wrapper.text()).toContain('$130.00 a night')
      expect(wrapper.text()).not.toContain('$120.00 a night')
    })
  })

  describe('editing the stay', () => {
    const find = (name) => wrapper.find(`[data-test="${name}"]`)
    const setCheckOut = (value) => wrapper.find('[data-test="check-out"] input').setValue(value)
    const check = async () => {
      await wrapper.find('form').trigger('submit')
      await flushPromises()
    }

    it('hides the answer until the guest presses Check', async () => {
      mockStay()
      await mountRoom({ query: STAY })
      expect(find('stay-edited').exists()).toBe(false)
      await setCheckOut(LATER_CHECK_OUT)
      expect(find('book-room').exists()).toBe(false)
      expect(wrapper.find('[role="status"] [data-test="stay-edited"]').text()).toBe(
        "Press Check to see if it's free for these dates.",
      )
    })

    it('brings the answer back when the edit is undone', async () => {
      mockStay()
      await mountRoom({ query: STAY })
      await setCheckOut(LATER_CHECK_OUT)
      expect(find('book-room').exists()).toBe(false)
      await setCheckOut(CHECK_OUT)
      expect(find('book-room').exists()).toBe(true)
      expect(find('stay-edited').exists()).toBe(false)
    })

    it('keeps the answer hidden when Check finds a problem', async () => {
      const api = mockStay()
      const { router } = await mountRoom({ query: STAY })
      await setCheckOut(CHECK_IN)
      await check()
      expect(find('book-room').exists()).toBe(false)
      expect(find('stay-edited').exists()).toBe(true)
      expect(router.currentRoute.value.query).toEqual(STAY)
      expect(api).toHaveBeenCalledTimes(2)
    })

    it('answers for the new stay after Check, never for the old one', async () => {
      let answer
      mockApi({
        [ROOM_TYPE]: () => json(200, GARDEN_QUEEN),
        [AVAILABILITY]: () => json(200, [OPTION]),
        [availability(2, LATER_CHECK_OUT)]: () => new Promise((resolve) => (answer = resolve)),
      })
      const { router } = await mountRoom({ query: STAY })
      await setCheckOut(LATER_CHECK_OUT)
      expect(find('book-room').exists()).toBe(false)
      await check()
      expect(find('book-room').exists()).toBe(false)
      expect(find('stay-edited').exists()).toBe(false)
      answer(json(200, [{ ...OPTION, total: '480.00' }]))
      await flushPromises()
      expect(find('stay-available').text()).toContain('$480.00')
      const target = router.resolve(find('book-room').attributes('href'))
      expect(target.query).toEqual({
        ...STAY,
        check_out: LATER_CHECK_OUT,
        room_type: '1',
        step: 'review',
      })
    })

    it('hides the answer when only the guest count changes', async () => {
      mockStay()
      await mountRoom({ query: STAY })
      wrapper.findComponent({ name: 'VSelect' }).vm.$emit('update:modelValue', 1)
      await flushPromises()
      expect(find('book-room').exists()).toBe(false)
      expect(find('stay-edited').exists()).toBe(true)
    })

    it('forgets the edit when the form is replaced for another room', async () => {
      mockApi({
        [ROOM_TYPE]: () => json(200, GARDEN_QUEEN),
        'GET /api/room-types/2/': () => json(200, { ...GARDEN_QUEEN, id: 2 }),
        [AVAILABILITY]: () => json(200, [OPTION, { ...OPTION, room_type_id: 2 }]),
      })
      const { router } = await mountRoom({ query: STAY })
      await setCheckOut(LATER_CHECK_OUT)
      await router.push({ name: 'room-detail', params: { id: '2' }, query: STAY })
      await flushPromises()
      expect(find('book-room').exists()).toBe(true)
    })

    it('replaces the history entry, so back leaves the page', async () => {
      mockApi({
        [ROOM_TYPE]: () => json(200, GARDEN_QUEEN),
        [AVAILABILITY]: () => json(200, [OPTION]),
        [availability(2, LATER_CHECK_OUT)]: () => json(200, [OPTION]),
      })
      const { router } = await mountRoom({ query: STAY, from: '/book' })
      await setCheckOut(LATER_CHECK_OUT)
      await check()
      expect(router.currentRoute.value.query.check_out).toBe(LATER_CHECK_OUT)
      router.back()
      await flushPromises()
      expect(router.currentRoute.value.name).toBe('booking')
    })
  })
})
