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
  num_guests: 2,
  total_price: '540.00',
}

function roomOption(id, name, maxGuests, newTotal, difference) {
  return {
    room_type_id: id,
    room_type_name: name,
    max_guests: maxGuests,
    available: newTotal !== null,
    new_total: newTotal,
    difference,
  }
}

const options = [
  roomOption(1, 'Deluxe King', 2, '540.00', '0.00'),
  roomOption(2, 'Junior Suite', 3, '600.00', '60.00'),
  roomOption(3, 'Standard Queen', 2, '450.00', '-90.00'),
  roomOption(4, 'Penthouse', 4, null, null),
]

function stubApi(
  changeResponse = new Response('{}', { status: 200 }),
  cancelResponse = jsonResponse({}),
) {
  const fetchMock = vi.fn((url, init) => {
    if (init?.method === 'PATCH') return Promise.resolve(changeResponse)
    if (init?.method === 'POST') return Promise.resolve(cancelResponse)
    const body = url.includes('modify-options') ? options : reservation
    return Promise.resolve(new Response(JSON.stringify(body), { status: 200 }))
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

function stubOptionsError(status, error) {
  const fetchMock = vi.fn((url) => {
    if (url.includes('modify-options')) return Promise.resolve(jsonResponse({ error }, status))
    return Promise.resolve(jsonResponse(reservation))
  })
  vi.stubGlobal('fetch', fetchMock)
}

function optionRequests(fetchMock) {
  return fetchMock.mock.calls.map(([url]) => url).filter((url) => url.includes('modify-options'))
}

function changeRequests(fetchMock) {
  return fetchMock.mock.calls.filter(([, init]) => init?.method === 'PATCH')
}

function jsonResponse(body, status = 200) {
  return new Response(JSON.stringify(body), { status })
}

async function chooseRoom(wrapper, name) {
  const button = wrapper
    .findAll('button')
    .find((candidate) => candidate.text() === `Choose ${name}`)
  await button.trigger('click')
}

function buttonNamed(wrapper, label) {
  return wrapper.findAll('button').find((button) => button.text() === label)
}

async function confirm(wrapper) {
  await wrapper.get('button.primary').trigger('click')
  await flushPromises()
}

// Stands in for the payment form, whose own tests cover Stripe.
const PaymentFormStub = {
  props: ['reservationId'],
  emits: ['paid'],
  template:
    '<button class="pay-stub" :data-id="reservationId" @click="$emit(\'paid\')">Pay</button>',
}

async function mountAt(url, mountOptions = {}) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/account/reservations', component: { template: '<p>list</p>' } },
      { path: '/account/reservations/:id/modify', component: ModifyReservationView },
    ],
  })
  router.push(url)
  await router.isReady()
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const plugins = [router, [VueQueryPlugin, { queryClient }]]
  const global = { plugins, stubs: { PaymentForm: PaymentFormStub } }
  const wrapper = mount(ModifyReservationView, { global, ...mountOptions })
  await flushPromises()
  return { wrapper, router }
}

// Stand in for a guest far from the hotel, whose own date can differ from the hotel's. Node
// switches the local time zone as soon as TZ is set (the tests run in Node, not a browser).
function setGuestTimeZone(timeZone) {
  globalThis.process.env.TZ = timeZone
}

function setClock(isoTimestamp) {
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date(isoTimestamp))
}

describe('ModifyReservationView', () => {
  const ownTimeZone = Intl.DateTimeFormat().resolvedOptions().timeZone

  afterEach(() => {
    vi.unstubAllGlobals()
    vi.useRealTimers()
    setGuestTimeZone(ownTimeZone)
  })

  it('starts from the current stay and shows every room type with its price difference', async () => {
    const fetchMock = stubApi()
    const { wrapper } = await mountAt('/account/reservations/7/modify')
    expect(optionRequests(fetchMock)).toEqual([
      '/api/reservations/7/modify-options/?check_in=2027-01-05&check_out=2027-01-08&guests=2',
    ])
    const text = wrapper.text()
    expect(text).toContain('Current room')
    expect(text).toContain('No change in price')
    expect(text).toContain('You pay $60.00 more')
    expect(text).toContain('You get $90.00 back')
    expect(text).toContain('Not available for these dates')
  })

  it('is a labelled section, leaving the main landmark to the app layout', async () => {
    stubApi()
    const { wrapper } = await mountAt('/account/reservations/7/modify')
    expect(wrapper.find('main').exists()).toBe(false)
    const section = wrapper.get('section[aria-labelledby="modify-reservation-title"]')
    expect(section.get('#modify-reservation-title').text()).toBe('Change reservation')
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

  it.each([
    [400, 'validation_error', "Check-in can't be in the past.", "Check-in can't be in the past."],
    [409, 'modification_not_allowed', 'No.', 'This reservation can no longer be changed.'],
    [500, 'server_error', 'Oops.', "We couldn't check availability. Please try again."],
  ])('explains a %i %s from the room options', async (status, code, serverMessage, message) => {
    stubOptionsError(status, { code, message: serverMessage })
    const { wrapper } = await mountAt('/account/reservations/7/modify')
    expect(wrapper.get('[role="alert"]').text()).toBe(message)
  })

  it("doesn't offer past check-in dates or a check-out on or before check-in", async () => {
    setClock('2027-01-02T18:00:00Z')
    stubApi()
    const { wrapper } = await mountAt('/account/reservations/7/modify')
    const [checkIn, checkOut] = wrapper.findAll('input[type="date"]')
    expect(checkIn.attributes('min')).toBe('2027-01-02')
    expect(checkOut.attributes('min')).toBe('2027-01-06')
  })

  it("counts the earliest dates from the hotel's today, not the guest's", async () => {
    setGuestTimeZone('Asia/Tokyo')
    // 12:00 on January 2 in Tokyo is still 21:00 on January 1 at the hotel.
    setClock('2027-01-02T03:00:00Z')
    expect(new Date().getDate()).toBe(2)
    stubApi()
    const { wrapper } = await mountAt('/account/reservations/7/modify?check_in=')
    const [checkIn, checkOut] = wrapper.findAll('input[type="date"]')
    expect(checkIn.attributes('min')).toBe('2027-01-01')
    expect(checkOut.attributes('min')).toBe('2027-01-02')
  })

  it("moves the earliest dates on after the hotel's midnight when a date is focused", async () => {
    setClock('2027-01-02T05:30:00Z')
    stubApi()
    const { wrapper } = await mountAt('/account/reservations/7/modify?check_in=')
    const [checkIn, checkOut] = wrapper.findAll('input[type="date"]')
    expect(checkIn.attributes('min')).toBe('2027-01-01')
    vi.setSystemTime(new Date('2027-01-02T06:30:00Z'))
    await checkIn.trigger('focus')
    expect(checkIn.attributes('min')).toBe('2027-01-02')
    expect(checkOut.attributes('min')).toBe('2027-01-03')
  })

  it("doesn't offer the current room when nothing about the stay has changed", async () => {
    stubApi()
    const { wrapper } = await mountAt('/account/reservations/7/modify')
    const labels = wrapper.findAll('button').map((button) => button.text())
    expect(labels).toEqual(['Choose Junior Suite', 'Choose Standard Queen'])
  })

  it('confirms a cheaper room and shows the refund', async () => {
    const newReservation = { ...reservation, room_type_id: 3 }
    const changed = { result: 'changed', reservation: newReservation, refund: '90.00' }
    const fetchMock = stubApi(jsonResponse(changed))
    const { wrapper } = await mountAt('/account/reservations/7/modify')
    await chooseRoom(wrapper, 'Standard Queen')
    expect(wrapper.text()).toContain('You get $90.00 back')
    await confirm(wrapper)
    const [[url, init]] = changeRequests(fetchMock)
    expect(url).toBe('/api/reservations/7/')
    const newStay = { room_type_id: 3, check_in: '2027-01-05', check_out: '2027-01-08', guests: 2 }
    expect(JSON.parse(init.body)).toEqual(newStay)
    expect(wrapper.get('[role="status"]').text()).toBe(
      'Your reservation has been changed. $90.00 will be refunded to your card.',
    )
  })

  it('holds a more expensive room until the difference is paid', async () => {
    const upgrade = { id: 31, amount_due: '60.00', hold_expires_at: '2027-01-01T15:45:00' }
    stubApi(jsonResponse({ result: 'payment_required', upgrade }))
    const { wrapper } = await mountAt('/account/reservations/7/modify')
    await chooseRoom(wrapper, 'Junior Suite')
    expect(wrapper.get('button.primary').text()).toBe('Continue to pay $60.00')
    await confirm(wrapper)
    const status = wrapper.get('[role="status"]').text()
    expect(status).toContain('held until 3:45 PM')
    expect(status).toContain('Pay $60.00 to finish the change')
  })

  it('pays for the held upgrade and says the change is being confirmed', async () => {
    const upgrade = { id: 31, amount_due: '60.00', hold_expires_at: '2027-01-01T15:45:00' }
    stubApi(jsonResponse({ result: 'payment_required', upgrade }))
    const { wrapper } = await mountAt('/account/reservations/7/modify')
    await chooseRoom(wrapper, 'Junior Suite')
    await confirm(wrapper)
    const pay = wrapper.get('.pay-stub')
    expect(pay.attributes('data-id')).toBe('31')

    await pay.trigger('click')
    expect(wrapper.get('[data-test="upgrade-paid"]').text()).toBe(
      'Payment received. Your change is being confirmed.',
    )
    expect(wrapper.find('.pay-stub').exists()).toBe(false)
    expect(buttonNamed(wrapper, 'Keep my current room')).toBeUndefined()
  })

  it('says when a cheaper change is past the refund deadline', async () => {
    stubApi()
    const lateOptions = [roomOption(3, 'Standard Queen', 2, '450.00', '0.00')]
    vi.mocked(fetch).mockImplementation((url) => {
      const body = url.includes('modify-options') ? lateOptions : reservation
      return Promise.resolve(jsonResponse(body))
    })
    const { wrapper } = await mountAt('/account/reservations/7/modify')
    await chooseRoom(wrapper, 'Standard Queen')
    expect(wrapper.text()).toContain(
      "It's past your full refund deadline, so the lower price isn't refunded.",
    )
  })

  it('explains a room that was just booked and lets the guest go back', async () => {
    const taken = { error: { code: 'room_unavailable', message: 'Taken.' } }
    stubApi(jsonResponse(taken, 409))
    const { wrapper } = await mountAt('/account/reservations/7/modify')
    await chooseRoom(wrapper, 'Junior Suite')
    await confirm(wrapper)
    expect(wrapper.get('[role="alert"]').text()).toBe(
      'That room was just booked for your dates. Please choose another room or different dates.',
    )
    await wrapper
      .findAll('button')
      .find((button) => button.text() === 'Back')
      .trigger('click')
    expect(wrapper.find('.option-list').exists()).toBe(true)
  })

  it('releases the held room when the guest keeps the current one', async () => {
    const upgrade = { id: 31, amount_due: '60.00', hold_expires_at: '2027-01-01T15:45:00' }
    const fetchMock = stubApi(jsonResponse({ result: 'payment_required', upgrade }))
    const { wrapper } = await mountAt('/account/reservations/7/modify')
    await chooseRoom(wrapper, 'Junior Suite')
    await confirm(wrapper)
    await buttonNamed(wrapper, 'Keep my current room').trigger('click')
    await flushPromises()
    const cancelRequests = fetchMock.mock.calls.filter(([, init]) => init?.method === 'POST')
    expect(cancelRequests.map(([url]) => url)).toEqual(['/api/reservations/31/cancel/'])
    expect(wrapper.get('[role="status"]').text()).toBe('Your current reservation is unchanged.')
    expect(wrapper.find('a[href="/account/reservations"]').exists()).toBe(true)
  })

  it('says so when the held room could not be released', async () => {
    const upgrade = { id: 31, amount_due: '60.00', hold_expires_at: '2027-01-01T15:45:00' }
    stubApi(jsonResponse({ result: 'payment_required', upgrade }), jsonResponse({}, 500))
    const { wrapper } = await mountAt('/account/reservations/7/modify')
    await chooseRoom(wrapper, 'Junior Suite')
    await confirm(wrapper)
    await buttonNamed(wrapper, 'Keep my current room').trigger('click')
    await flushPromises()
    expect(wrapper.get('[role="alert"]').text()).toBe(
      "We couldn't release the held room. Please try again.",
    )
    expect(wrapper.get('[role="status"]').text()).toContain('held until 3:45 PM')
  })

  it('explains a change that is already waiting for payment', async () => {
    const pending = { error: { code: 'upgrade_pending', message: 'Pending.' } }
    stubApi(jsonResponse(pending, 409))
    const { wrapper } = await mountAt('/account/reservations/7/modify')
    await chooseRoom(wrapper, 'Junior Suite')
    await confirm(wrapper)
    expect(wrapper.get('[role="alert"]').text()).toBe(
      'You already have a change waiting for payment. To start again, cancel it in My ' +
        'reservations, where it shows as Awaiting payment, or wait for its hold to run out.',
    )
    const link = wrapper.get('.confirm-change a[href="/account/reservations"]')
    expect(link.text()).toBe('Go to my reservations')
  })

  it('moves focus to the result after a confirmed change', async () => {
    const changed = { result: 'changed', reservation, refund: '90.00' }
    stubApi(jsonResponse(changed))
    const { wrapper } = await mountAt('/account/reservations/7/modify', { attachTo: document.body })
    await chooseRoom(wrapper, 'Standard Queen')
    await confirm(wrapper)
    expect(document.activeElement).toBe(wrapper.get('[role="status"]').element)
    wrapper.unmount()
  })

  it('moves focus to Back after a failed change and to the room options after Back', async () => {
    const taken = { error: { code: 'room_unavailable', message: 'Taken.' } }
    stubApi(jsonResponse(taken, 409))
    const { wrapper } = await mountAt('/account/reservations/7/modify', { attachTo: document.body })
    await chooseRoom(wrapper, 'Junior Suite')
    await confirm(wrapper)
    expect(document.activeElement).toBe(buttonNamed(wrapper, 'Back').element)
    await buttonNamed(wrapper, 'Back').trigger('click')
    await flushPromises()
    expect(document.activeElement).toBe(wrapper.get('.option-list').element)
    wrapper.unmount()
  })
})
