import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { createVuetify } from 'vuetify'

import ManageRoomsView from '@/views/manage/ManageRoomsView.vue'
import { json, mockApi } from './helpers'

// jsdom lacks visualViewport, which Vuetify's dialogs read to place themselves.
globalThis.visualViewport ??= Object.assign(new EventTarget(), {
  width: 1024,
  height: 768,
  offsetLeft: 0,
  offsetTop: 0,
  scale: 1,
})

const LIST = 'GET /api/rooms/'
const TYPES = 'GET /api/room-types/'
const TYPE_LIST = [
  { id: 1, name: 'Garden Queen', max_guests: 2, nightly_price: '129.00', amenities: [] },
  { id: 2, name: 'Suite', max_guests: 4, nightly_price: '310.00', amenities: [] },
]
const R101 = {
  id: 1,
  number: '101',
  floor: 1,
  room_type: 1,
  room_type_name: 'Garden Queen',
  is_active: true,
}
const R102 = { ...R101, id: 2, number: '102' }
const R301 = {
  id: 3,
  number: '301',
  floor: 3,
  room_type: 2,
  room_type_name: 'Suite',
  is_active: false,
}

let wrapper
let queryClient

async function mountView() {
  const stub = { template: '<div />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'home', component: stub },
      { path: '/manage/rooms', name: 'manage-rooms', component: ManageRoomsView },
      { path: '/manage/room-types', name: 'manage-room-types', component: stub },
      { path: '/manage/amenities', name: 'manage-amenities', component: stub },
    ],
  })
  await router.push('/manage/rooms')
  await router.isReady()
  queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  wrapper = mount(ManageRoomsView, {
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
  const input = inPage(`[data-test="${field}"] input`)
  input.value = value
  input.dispatchEvent(new Event('input'))
  await flushPromises()
}

/** Pick in a Vuetify select by its data-test, as a choice from its menu would. */
async function choose(field, value) {
  const select = wrapper
    .findAllComponents({ name: 'VSelect' })
    .find((component) => component.vm.$attrs['data-test'] === field)
  select.vm.$emit('update:modelValue', value)
  await flushPromises()
}

function rows() {
  return wrapper.findAll('[data-test="room-row"]').map((row) =>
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

describe('ManageRoomsView', () => {
  afterEach(() => {
    wrapper?.unmount()
    queryClient?.clear()
    vi.unstubAllGlobals()
  })

  it('lists every room, inactive ones included', async () => {
    mockApi({ [LIST]: () => json(200, [R101, R102, R301]) })
    await mountView()
    expect(rows()).toEqual([
      ['101', '1', 'Garden Queen', 'Active'],
      ['102', '1', 'Garden Queen', 'Active'],
      ['301', '3', 'Suite', 'Inactive'],
    ])
    expect(wrapper.get('[data-test="count"]').text()).toBe('Showing 3 of 3 rooms')
  })

  it('says when there are no rooms yet', async () => {
    mockApi({ [LIST]: () => json(200, []) })
    await mountView()
    expect(wrapper.get('[data-test="empty"]').text()).toBe('No rooms yet.')
  })

  it('offers to try again when the list fails to load', async () => {
    const replies = [json(500, {}), json(200, [R101])]
    mockApi({ [LIST]: () => replies.shift() })
    await mountView()
    expect(wrapper.get('[role="alert"]').text()).toContain('Something went wrong')
    await wrapper.get('[data-test="retry-load"]').trigger('click')
    await flushPromises()
    expect(rows()).toHaveLength(1)
  })

  it('filters by room type and by status', async () => {
    mockApi({ [LIST]: () => json(200, [R101, R102, R301]) })
    await mountView()

    await choose('type-filter', 2)
    expect(rows().map((row) => row[0])).toEqual(['301'])

    await choose('type-filter', null)
    const active = wrapper
      .findAll('[data-test="status-filter"] button')
      .find((button) => button.text() === 'Active')
    await active.trigger('click')
    expect(rows().map((row) => row[0])).toEqual(['101', '102'])
    expect(wrapper.get('[data-test="count"]').text()).toBe('Showing 2 of 3 rooms')

    await choose('type-filter', 2)
    expect(wrapper.get('[data-test="no-matches"]').text()).toBe('No rooms match these filters.')
  })

  it('adds a room', async () => {
    let list = [R101]
    const api = mockApi({
      [LIST]: () => json(200, list),
      [TYPES]: () => json(200, TYPE_LIST),
      'POST /api/rooms/': (options) => {
        const created = { id: 4, room_type_name: 'Suite', ...JSON.parse(options.body) }
        list = [R101, created]
        return json(201, created)
      },
    })
    await mountView()
    await wrapper.get('[data-test="add-room"]').trigger('click')
    await flushPromises()
    await type('room-number', ' 402 ')
    await type('room-floor', '4')
    await choose('room-type', 2)
    await click('[data-test="save-room"]')

    expect(sent(api, 'POST')).toEqual({
      number: '402',
      floor: 4,
      room_type: 2,
      is_active: true,
    })
    expect(inPage('[data-test="room-dialog"]')).toBeNull()
    expect(rows().map((row) => row[0])).toEqual(['101', '402'])
    expect(wrapper.get('[data-test="notice"]').text()).toContain('Room 402 added.')
  })

  it('checks the fields before sending anything', async () => {
    const api = mockApi({ [LIST]: () => json(200, []), [TYPES]: () => json(200, TYPE_LIST) })
    await mountView()
    await wrapper.get('[data-test="add-room"]').trigger('click')
    await flushPromises()
    await type('room-floor', '1.5')
    await click('[data-test="save-room"]')

    const dialog = inPage('[data-test="room-dialog"]').textContent
    expect(dialog).toContain('Enter a room number.')
    expect(dialog).toContain('Enter the floor as a whole number.')
    expect(dialog).toContain('Choose a room type.')
    expect(api.mock.calls.some(([, options]) => options?.method === 'POST')).toBe(false)
  })

  it('edits a room and shows why a smaller room type was refused', async () => {
    const api = mockApi({
      [LIST]: () => json(200, [R301]),
      [TYPES]: () => json(200, TYPE_LIST),
      'PATCH /api/rooms/3/': () =>
        json(400, {
          error: {
            code: 'validation_error',
            message: 'Please check the highlighted fields.',
            fields: {
              room_type: [
                'Garden Queen holds at most 2 guests, but this room has a reservation for 4.',
              ],
            },
          },
        }),
    })
    await mountView()
    await wrapper.get('[data-test="edit"]').trigger('click')
    await flushPromises()
    expect(inPage('[data-test="room-number"] input').value).toBe('301')
    await choose('room-type', 1)
    await click('[data-test="save-room"]')

    expect(sent(api, 'PATCH')).toEqual({ number: '301', floor: 3, room_type: 1, is_active: false })
    const field = inPage('[data-test="room-type"]').closest('.v-input')
    expect(field.textContent).toContain('has a reservation for 4.')
    expect(inPage('[data-test="room-dialog"]')).not.toBeNull()
  })

  it('makes a room inactive straight from the table', async () => {
    let list = [R101]
    const api = mockApi({
      [LIST]: () => json(200, list),
      'PATCH /api/rooms/1/': (options) => {
        list = [{ ...R101, ...JSON.parse(options.body) }]
        return json(200, list[0])
      },
    })
    await mountView()
    await wrapper.get('[data-test="toggle-active"]').trigger('click')
    await flushPromises()

    expect(sent(api, 'PATCH')).toEqual({ is_active: false })
    expect(rows()[0][3]).toBe('Inactive')
    expect(wrapper.get('[data-test="notice"]').text()).toContain(
      "Room 101 is inactive. Guests can't book it.",
    )
    expect(wrapper.get('[data-test="toggle-active"]').text()).toBe('Make active')
  })

  it('deletes a room only after confirming', async () => {
    let list = [R101, R102]
    const api = mockApi({
      [LIST]: () => json(200, list),
      'DELETE /api/rooms/2/': () => {
        list = [R101]
        return new Response(null, { status: 204 })
      },
    })
    await mountView()
    await wrapper.findAll('[data-test="delete"]')[1].trigger('click')
    await flushPromises()
    expect(inPage('[data-test="delete-dialog"]').textContent).toContain('Delete room 102?')
    expect(api.mock.calls.some(([, options]) => options?.method === 'DELETE')).toBe(false)

    await click('[data-test="confirm-delete"]')
    expect(rows().map((row) => row[0])).toEqual(['101'])
    expect(wrapper.get('[data-test="notice"]').text()).toContain('Room 102 deleted.')
  })

  it('explains that a booked room is made inactive instead', async () => {
    mockApi({
      [LIST]: () => json(200, [R101]),
      'DELETE /api/rooms/1/': () =>
        json(409, {
          error: {
            code: 'in_use',
            message:
              "This room has reservations, so it can't be deleted. Make it inactive instead.",
          },
        }),
    })
    await mountView()
    await wrapper.get('[data-test="delete"]').trigger('click')
    await flushPromises()
    await click('[data-test="confirm-delete"]')

    expect(inPage('[data-test="delete-dialog"]').textContent).toContain(
      "This room has reservations, so it can't be deleted. Make it inactive instead.",
    )
    expect(rows()).toHaveLength(1)
  })
})
