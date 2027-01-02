import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { createVuetify } from 'vuetify'

import ManageRoomTypesView from '@/views/manage/ManageRoomTypesView.vue'
import { json, mockApi } from './helpers'

// jsdom lacks visualViewport, which Vuetify's dialogs read to place themselves.
globalThis.visualViewport ??= Object.assign(new EventTarget(), {
  width: 1024,
  height: 768,
  offsetLeft: 0,
  offsetTop: 0,
  scale: 1,
})

const LIST = 'GET /api/room-types/'
const AMENITIES = 'GET /api/amenities/'
const AMENITY_LIST = [
  { id: 1, name: 'Coffee maker' },
  { id: 2, name: 'Wi-Fi' },
]
const QUEEN = {
  id: 1,
  name: 'Garden Queen',
  description: 'A quiet queen room facing the garden.',
  max_guests: 2,
  nightly_price: '129.00',
  amenities: ['Wi-Fi'],
}
const SUITE = {
  id: 2,
  name: 'Suite',
  description: '',
  max_guests: 4,
  nightly_price: '310.00',
  amenities: [],
}

let wrapper
let queryClient

async function mountView() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'home', component: { template: '<div />' } },
      { path: '/manage/room-types', name: 'manage-room-types', component: ManageRoomTypesView },
      { path: '/manage/amenities', name: 'manage-amenities', component: { template: '<div />' } },
      { path: '/manage/rooms', name: 'manage-rooms', component: { template: '<div />' } },
    ],
  })
  await router.push('/manage/room-types')
  await router.isReady()
  queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  wrapper = mount(ManageRoomTypesView, {
    attachTo: document.body,
    global: { plugins: [router, [VueQueryPlugin, { queryClient }], createVuetify()] },
  })
  await flushPromises()
}

/** Dialogs render at the end of the page, outside the component. */
function inPage(selector) {
  return document.body.querySelector(selector)
}

async function click(selector) {
  inPage(selector).click()
  await flushPromises()
}

async function type(field, value) {
  const input = inPage(`[data-test="${field}"] input, [data-test="${field}"] textarea`)
  input.value = value
  input.dispatchEvent(new Event('input'))
  await flushPromises()
}

async function tick(amenity) {
  const box = [...document.body.querySelectorAll('[data-test="room-type-amenities"] input')].find(
    (input) => input.value === amenity,
  )
  box.click()
  await flushPromises()
}

function rows() {
  return wrapper.findAll('[data-test="room-type-row"]').map((row) =>
    row
      .findAll('td')
      .slice(0, 4)
      .map((cell) => cell.text()),
  )
}

function sent(api, method) {
  const call = api.mock.calls.find(([, options]) => options?.method === method)
  return call && JSON.parse(call[1].body)
}

describe('ManageRoomTypesView', () => {
  afterEach(() => {
    wrapper?.unmount()
    queryClient?.clear()
    vi.unstubAllGlobals()
  })

  it('lists the room types with their guests, price and amenities', async () => {
    mockApi({ [LIST]: () => json(200, [QUEEN, SUITE]) })
    await mountView()
    expect(rows()).toEqual([
      ['Garden Queen', '2', '$129.00', 'Wi-Fi'],
      ['Suite', '4', '$310.00', 'None'],
    ])
  })

  it('says when there are no room types yet', async () => {
    mockApi({ [LIST]: () => json(200, []) })
    await mountView()
    expect(wrapper.get('[data-test="empty"]').text()).toBe('No room types yet.')
  })

  it('offers to try again when the list fails to load', async () => {
    const replies = [json(500, {}), json(200, [QUEEN])]
    mockApi({ [LIST]: () => replies.shift() })
    await mountView()
    expect(wrapper.get('[role="alert"]').text()).toContain('Something went wrong')
    await wrapper.get('[data-test="retry-load"]').trigger('click')
    await flushPromises()
    expect(rows()).toHaveLength(1)
  })

  it('adds a room type with the amenities ticked', async () => {
    let list = [QUEEN]
    const api = mockApi({
      [LIST]: () => json(200, list),
      [AMENITIES]: () => json(200, AMENITY_LIST),
      'POST /api/room-types/': (options) => {
        const created = { id: 3, ...JSON.parse(options.body) }
        list = [QUEEN, created]
        return json(201, created)
      },
    })
    await mountView()
    await wrapper.get('[data-test="add-room-type"]').trigger('click')
    await flushPromises()
    await type('room-type-name', ' Family Room ')
    await type('room-type-description', 'Two queen beds.')
    await type('room-type-guests', '4')
    await type('room-type-price', '189.5')
    await tick('Coffee maker')
    await click('[data-test="save-room-type"]')

    expect(sent(api, 'POST')).toEqual({
      name: 'Family Room',
      description: 'Two queen beds.',
      max_guests: 4,
      nightly_price: '189.50',
      amenities: ['Coffee maker'],
    })
    expect(inPage('[data-test="room-type-dialog"]')).toBeNull()
    expect(rows().map((row) => row[0])).toEqual(['Garden Queen', 'Family Room'])
    expect(wrapper.get('[data-test="notice"]').text()).toContain('Family Room added.')
  })

  it('edits a room type, starting from its current values', async () => {
    const api = mockApi({
      [LIST]: () => json(200, [QUEEN]),
      [AMENITIES]: () => json(200, AMENITY_LIST),
      'PATCH /api/room-types/1/': (options) => json(200, { ...QUEEN, ...JSON.parse(options.body) }),
    })
    await mountView()
    await wrapper.get('[data-test="edit"]').trigger('click')
    await flushPromises()
    expect(inPage('[data-test="room-type-name"] input').value).toBe('Garden Queen')
    expect(inPage('[data-test="room-type-price"] input').value).toBe('129.00')
    await type('room-type-price', '139')
    await tick('Wi-Fi')
    await click('[data-test="save-room-type"]')

    expect(sent(api, 'PATCH')).toEqual({
      name: 'Garden Queen',
      description: 'A quiet queen room facing the garden.',
      max_guests: 2,
      nightly_price: '139.00',
      amenities: [],
    })
    expect(wrapper.get('[data-test="notice"]').text()).toContain('Garden Queen saved.')
  })

  it('checks the fields before sending anything', async () => {
    const api = mockApi({ [LIST]: () => json(200, []), [AMENITIES]: () => json(200, []) })
    await mountView()
    await wrapper.get('[data-test="add-room-type"]').trigger('click')
    await flushPromises()
    await type('room-type-guests', '0')
    await type('room-type-price', '12.345')
    await click('[data-test="save-room-type"]')

    const dialog = inPage('[data-test="room-type-dialog"]').textContent
    expect(dialog).toContain('Enter a name.')
    expect(dialog).toContain('Enter a whole number of guests, 1 or more.')
    expect(dialog).toContain('Enter a price in dollars, such as 129 or 129.50.')
    expect(api.mock.calls.some(([, options]) => options?.method === 'POST')).toBe(false)
  })

  it("shows the server's reason under the field, such as a booked stay's guests", async () => {
    mockApi({
      [LIST]: () => json(200, [QUEEN]),
      [AMENITIES]: () => json(200, AMENITY_LIST),
      'PATCH /api/room-types/1/': () =>
        json(400, {
          error: {
            code: 'validation_error',
            message: 'Please check the highlighted fields.',
            fields: { max_guests: ['104 has a reservation for 2 guests.'] },
          },
        }),
    })
    await mountView()
    await wrapper.get('[data-test="edit"]').trigger('click')
    await flushPromises()
    await type('room-type-guests', '1')
    await click('[data-test="save-room-type"]')

    const guests = inPage('[data-test="room-type-guests"]').closest('.v-input')
    expect(guests.textContent).toContain('104 has a reservation for 2 guests.')
    expect(inPage('[data-test="room-type-dialog"]')).not.toBeNull()
  })

  it('deletes a room type only after confirming', async () => {
    let list = [QUEEN, SUITE]
    const api = mockApi({
      [LIST]: () => json(200, list),
      'DELETE /api/room-types/2/': () => {
        list = [QUEEN]
        return new Response(null, { status: 204 })
      },
    })
    await mountView()
    await wrapper.findAll('[data-test="delete"]')[1].trigger('click')
    await flushPromises()
    expect(inPage('[data-test="delete-dialog"]').textContent).toContain('Delete Suite?')
    expect(api.mock.calls.some(([, options]) => options?.method === 'DELETE')).toBe(false)

    await click('[data-test="confirm-delete"]')
    expect(rows().map((row) => row[0])).toEqual(['Garden Queen'])
    expect(wrapper.get('[data-test="notice"]').text()).toContain('Suite deleted.')
  })

  it('explains why a room type with rooms is kept', async () => {
    mockApi({
      [LIST]: () => json(200, [QUEEN]),
      'DELETE /api/room-types/1/': () =>
        json(409, {
          error: {
            code: 'in_use',
            message: 'This room type still has rooms. Move or delete them first.',
          },
        }),
    })
    await mountView()
    await wrapper.get('[data-test="delete"]').trigger('click')
    await flushPromises()
    await click('[data-test="confirm-delete"]')

    expect(inPage('[data-test="delete-dialog"]').textContent).toContain(
      'This room type still has rooms. Move or delete them first.',
    )
    expect(rows()).toHaveLength(1)
  })
})
