import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { createVuetify } from 'vuetify'

import BookingView from '@/views/BookingView.vue'
import { useSessionStore } from '@/stores/session'
import { addDays, hotelToday } from '@/utils/format'
import { json, mockApi, profile } from './helpers'

const CHECK_IN = addDays(hotelToday(), 10)
const CHECK_OUT = addDays(hotelToday(), 13)
const STAY = { check_in: CHECK_IN, check_out: CHECK_OUT, guests: '2' }
const AVAILABILITY = `GET /api/availability/?check_in=${CHECK_IN}&check_out=${CHECK_OUT}&guests=2`

const OPTIONS = [
  {
    room_type_id: 1,
    room_type_name: 'Garden Queen',
    description: 'A quiet room by the garden.',
    max_guests: 2,
    nightly_price: '120.00',
    amenities: ['Wi-Fi'],
    available: true,
    total: '360.00',
  },
  {
    room_type_id: 2,
    room_type_name: 'Willow Suite',
    description: '',
    max_guests: 4,
    nightly_price: '250.00',
    amenities: [],
    available: false,
    total: null,
  },
  {
    room_type_id: 3,
    room_type_name: 'Single',
    description: '',
    max_guests: 1,
    nightly_price: '310.00',
    amenities: [],
    available: false,
    total: null,
  },
]

let wrapper
let queryClient

async function mountBooking({ query = {}, signedIn = false } = {}) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const session = useSessionStore()
  if (signedIn) session.setUser(profile())
  const stub = { template: '<div />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/book', name: 'booking', component: BookingView },
      { path: '/book/hold/:id', name: 'booking-hold', component: stub },
      { path: '/login', name: 'login', component: stub },
      { path: '/rooms/:id', name: 'room-detail', component: stub },
    ],
  })
  await router.push({ name: 'booking', query })
  await router.isReady()
  queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  wrapper = mount(BookingView, {
    global: { plugins: [pinia, router, [VueQueryPlugin, { queryClient }], createVuetify()] },
  })
  await flushPromises()
  return { router, session }
}

describe('BookingView', () => {
  afterEach(() => {
    wrapper?.unmount()
    queryClient?.clear()
    vi.unstubAllGlobals()
  })

  it('asks for a stay without dates, and explains what is missing', async () => {
    const api = mockApi({})
    await mountBooking()
    expect(wrapper.find('[data-test="pick-dates"]').exists()).toBe(true)
    expect(wrapper.find('.v-skeleton-loader').exists()).toBe(false)
    expect(api).not.toHaveBeenCalled()
    await wrapper.find('form').trigger('submit')
    expect(wrapper.text()).toContain('Choose a check-in date.')
    expect(wrapper.text()).toContain('Choose a check-out date.')
  })

  it('puts the stay in the URL and shows its rooms', async () => {
    mockApi({ [AVAILABILITY]: () => json(200, OPTIONS) })
    const { router } = await mountBooking()
    await wrapper.find('[data-test="check-in"] input').setValue(CHECK_IN)
    await wrapper.find('[data-test="check-out"] input').setValue(CHECK_OUT)
    wrapper.findComponent({ name: 'VSelect' }).vm.$emit('update:modelValue', 2)
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ ...STAY, step: 'room' })
    expect(wrapper.findAll('[data-test="room-option"]')).toHaveLength(3)
    expect(wrapper.find('[data-test="pick-dates"]').exists()).toBe(false)
  })

  it('changes the stay above the results, keeping the filters', async () => {
    const later = addDays(CHECK_OUT, 1)
    mockApi({
      [AVAILABILITY]: () => json(200, OPTIONS),
      [AVAILABILITY.replace(CHECK_OUT, later)]: () => json(200, OPTIONS),
    })
    const { router } = await mountBooking({ query: { ...STAY, step: 'room', amenity: 'Wi-Fi' } })
    expect(wrapper.find('[data-test="stay-summary"]').text()).toContain('3 nights')
    await wrapper.find('[data-test="check-out"] input').setValue(later)
    // The summary names the stay the results are for, not the unsent edit.
    expect(wrapper.find('[data-test="stay-summary"]').text()).toContain('3 nights')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({
      ...STAY,
      check_out: later,
      step: 'room',
      amenity: ['Wi-Fi'],
    })
    expect(wrapper.find('[data-test="stay-summary"]').text()).toContain('4 nights')
  })

  it('opens old links to the stay step on the rooms', async () => {
    mockApi({ [AVAILABILITY]: () => json(200, OPTIONS) })
    await mountBooking({ query: { ...STAY, step: 'stay' } })
    expect(wrapper.findAll('[data-test="room-option"]')).toHaveLength(3)
  })

  it('keeps a check-in in the past out', async () => {
    const yesterday = addDays(hotelToday(), -1)
    await mountBooking({ query: { ...STAY, check_in: yesterday, step: 'room' } })
    expect(wrapper.find('[data-test="pick-dates"]').exists()).toBe(true)
    expect(wrapper.text()).toContain('Check-in must be today or later.')
  })

  it('lists room types from the URL stay, with the reason some are unavailable', async () => {
    const api = mockApi({ [AVAILABILITY]: () => json(200, OPTIONS) })
    await mountBooking({ query: { ...STAY, step: 'room' } })
    expect(api).toHaveBeenCalledTimes(1)

    const cards = wrapper.findAll('[data-test="room-option"]')
    expect(cards).toHaveLength(3)
    expect(cards.every((card) => card.find('[data-test="photo-placeholder"]').exists())).toBe(true)
    expect(cards[0].find('[data-test="room-total"]').text()).toContain('$360.00')
    expect(cards[1].text()).toContain('Fully booked for these dates')
    expect(cards[2].text()).toContain('Sleeps at most 1 guest')
    expect(cards[2].text()).not.toContain('1 guests')
  })

  it('links every room to its details, keeping the stay and filters', async () => {
    mockApi({ [AVAILABILITY]: () => json(200, OPTIONS) })
    const { router } = await mountBooking({ query: { ...STAY, step: 'room' } })
    const links = () => wrapper.findAll('[data-test="room-details"]')
    expect(links()).toHaveLength(3)
    // Details is the only action on a card: guests book from the room's page.
    expect(wrapper.findAll('[data-test="room-option"] .v-btn')).toHaveLength(3)
    expect(links()[0].attributes('aria-label')).toBe('View details of Garden Queen')

    await router.push({ name: 'booking', query: { ...STAY, step: 'room', amenity: 'Wi-Fi' } })
    await flushPromises()
    const target = router.resolve(links()[0].attributes('href'))
    expect(target.name).toBe('room-detail')
    expect(target.params.id).toBe('1')
    expect(target.query).toEqual({ ...STAY, amenity: 'Wi-Fi' })
  })

  it('says so when nothing is free', async () => {
    const none = OPTIONS.map((option) => ({ ...option, available: false, total: null }))
    mockApi({ [AVAILABILITY]: () => json(200, none) })
    await mountBooking({ query: { ...STAY, step: 'room' } })
    expect(wrapper.find('[data-test="no-rooms"]').exists()).toBe(true)
  })

  describe('room filters', () => {
    const names = () => wrapper.findAll('[data-test="room-option"] h3').map((title) => title.text())

    it('offers each amenity the room types have', async () => {
      mockApi({ [AVAILABILITY]: () => json(200, OPTIONS) })
      await mountBooking({ query: { ...STAY, step: 'room' } })
      expect(wrapper.find('[data-test="amenity-Wi-Fi"]').exists()).toBe(true)
      expect(wrapper.find('[data-test="clear-filters"]').exists()).toBe(false)
    })

    it('reads filters from the URL without asking the server again', async () => {
      const api = mockApi({ [AVAILABILITY]: () => json(200, OPTIONS) })
      await mountBooking({ query: { ...STAY, step: 'room', amenity: 'Wi-Fi' } })
      expect(api).toHaveBeenCalledTimes(1)
      expect(names()).toEqual(['Garden Queen'])
      expect(wrapper.find('[data-test="filter-count"]').text()).toBe('Showing 1 of 3 room types')
    })

    it('puts a chosen amenity in the URL', async () => {
      mockApi({ [AVAILABILITY]: () => json(200, OPTIONS) })
      const { router } = await mountBooking({ query: { ...STAY, step: 'room' } })
      await wrapper.find('[data-test="amenity-Wi-Fi"]').trigger('click')
      await flushPromises()
      expect(router.currentRoute.value.query).toEqual({ ...STAY, step: 'room', amenity: ['Wi-Fi'] })
      expect(names()).toEqual(['Garden Queen'])
    })

    it('hides booked-up room types when asked', async () => {
      mockApi({ [AVAILABILITY]: () => json(200, OPTIONS) })
      const { router } = await mountBooking({ query: { ...STAY, step: 'room' } })
      wrapper.findComponent({ name: 'VSwitch' }).vm.$emit('update:modelValue', true)
      await flushPromises()
      expect(router.currentRoute.value.query.available).toBe('1')
      expect(names()).toEqual(['Garden Queen'])
    })

    it('caps the nightly price', async () => {
      mockApi({ [AVAILABILITY]: () => json(200, OPTIONS) })
      await mountBooking({ query: { ...STAY, step: 'room', max_price: '130' } })
      expect(names()).toEqual(['Garden Queen'])
      expect(wrapper.find('[data-test="price-label"]').text()).toBe('Up to $130.00 a night')
    })

    it('sorts by price, highest first', async () => {
      mockApi({ [AVAILABILITY]: () => json(200, OPTIONS) })
      await mountBooking({ query: { ...STAY, step: 'room', sort: '-price' } })
      expect(names()).toEqual(['Single', 'Willow Suite', 'Garden Queen'])
    })

    it('says when nothing matches and clears the filters, keeping the stay', async () => {
      mockApi({ [AVAILABILITY]: () => json(200, OPTIONS) })
      const { router } = await mountBooking({
        query: { ...STAY, step: 'room', amenity: 'Hot tub', sort: 'name' },
      })
      expect(wrapper.find('[data-test="no-matches"]').exists()).toBe(true)
      await wrapper.find('[data-test="no-matches"] button').trigger('click')
      await flushPromises()
      expect(router.currentRoute.value.query).toEqual({ ...STAY, step: 'room', sort: 'name' })
      expect(names()).toHaveLength(3)
    })

    it('keeps the filters when moving between steps', async () => {
      mockApi({ [AVAILABILITY]: () => json(200, OPTIONS) })
      const { router } = await mountBooking({
        query: { ...STAY, room_type: '1', step: 'review', amenity: 'Wi-Fi' },
      })
      await wrapper.find('[data-test="change-stay"]').trigger('click')
      await flushPromises()
      expect(router.currentRoute.value.query).toEqual({
        ...STAY,
        room_type: '1',
        step: 'room',
        amenity: ['Wi-Fi'],
      })
    })
  })

  it('reviews the room type from the URL with its total', async () => {
    mockApi({ [AVAILABILITY]: () => json(200, OPTIONS) })
    await mountBooking({ query: { ...STAY, room_type: '1', step: 'review' } })
    expect(wrapper.find('[data-test="review-total"]').text()).toBe('$360.00')
  })

  it('asks for a room type before review', async () => {
    mockApi({ [AVAILABILITY]: () => json(200, OPTIONS) })
    await mountBooking({ query: { ...STAY, step: 'review' } })
    expect(wrapper.find('[data-test="step-room"]').exists()).toBe(true)
  })

  it('sends a signed-out guest to sign in and back to this exact step', async () => {
    mockApi({ [AVAILABILITY]: () => json(200, OPTIONS) })
    const query = { ...STAY, room_type: '1', step: 'review' }
    const { router } = await mountBooking({ query })
    const reviewPath = router.currentRoute.value.fullPath
    await wrapper.find('[data-test="sign-in-to-hold"]').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.name).toBe('login')
    expect(router.currentRoute.value.query.next).toBe(reviewPath)
    expect(reviewPath).toContain('room_type=1')
  })

  it('holds the room and opens the hold page', async () => {
    const api = mockApi({
      [AVAILABILITY]: () => json(200, OPTIONS),
      'POST /api/reservations/': () =>
        json(201, {
          id: 42,
          status: 'held',
          hold_expires_at: new Date(Date.now() + 15 * 60_000).toISOString(),
        }),
    })
    const { router } = await mountBooking({
      query: { ...STAY, room_type: '1', step: 'review' },
      signedIn: true,
    })
    await wrapper.find('[data-test="hold-room"]').trigger('click')
    await flushPromises()

    const [, options] = api.mock.calls.find(([url]) => url === '/api/reservations/')
    expect(JSON.parse(options.body)).toEqual({
      room_type_id: 1,
      check_in: CHECK_IN,
      check_out: CHECK_OUT,
      guests: 2,
    })
    expect(router.currentRoute.value.name).toBe('booking-hold')
    expect(router.currentRoute.value.params.id).toBe('42')
  })

  it('goes back to the room step when the room was just taken', async () => {
    const api = mockApi({
      [AVAILABILITY]: () => json(200, OPTIONS),
      'POST /api/reservations/': () =>
        json(409, {
          error: { code: 'room_unavailable', message: 'That room type was just booked.' },
        }),
    })
    const { router } = await mountBooking({
      query: { ...STAY, room_type: '1', step: 'review' },
      signedIn: true,
    })
    await wrapper.find('[data-test="hold-room"]').trigger('click')
    await flushPromises()

    expect(router.currentRoute.value.query.step).toBe('room')
    expect(wrapper.find('[data-test="notice"]').text()).toBe('That room type was just booked.')
    const availabilityCalls = api.mock.calls.filter(([url]) => url.startsWith('/api/availability/'))
    expect(availabilityCalls.length).toBeGreaterThan(1)
  })

  it('sends the guest to sign in again when the session ended', async () => {
    mockApi({
      [AVAILABILITY]: () => json(200, OPTIONS),
      'POST /api/reservations/': () =>
        json(401, { error: { code: 'not_authenticated', message: 'Please sign in.' } }),
    })
    const { router, session } = await mountBooking({
      query: { ...STAY, room_type: '1', step: 'review' },
      signedIn: true,
    })
    await wrapper.find('[data-test="hold-room"]').trigger('click')
    await flushPromises()
    expect(session.isAuthenticated).toBe(false)
    expect(router.currentRoute.value.name).toBe('login')
    expect(router.currentRoute.value.query.next).toContain('step=review')
  })

  it('treats a 403 on holding as an ended session, not a missing role', async () => {
    mockApi({
      [AVAILABILITY]: () => json(200, OPTIONS),
      'POST /api/reservations/': () =>
        json(403, { detail: 'Authentication credentials were not provided.' }),
    })
    const { router } = await mountBooking({
      query: { ...STAY, room_type: '1', step: 'review' },
      signedIn: true,
    })
    await wrapper.find('[data-test="hold-room"]').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.name).toBe('login')
  })

  it('shows other hold errors on the review step', async () => {
    mockApi({
      [AVAILABILITY]: () => json(200, OPTIONS),
      'POST /api/reservations/': () =>
        json(400, { error: { code: 'validation_error', message: 'Check-in is in the past.' } }),
    })
    const { router } = await mountBooking({
      query: { ...STAY, room_type: '1', step: 'review' },
      signedIn: true,
    })
    await wrapper.find('[data-test="hold-room"]').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query.step).toBe('review')
    expect(wrapper.text()).toContain('Check-in is in the past.')
  })
})
