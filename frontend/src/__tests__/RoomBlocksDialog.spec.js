import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { createVuetify } from 'vuetify'

import ManageRoomsView from '@/views/manage/ManageRoomsView.vue'
import { addDays, formatDate, hotelToday } from '@/utils/format'
import { json, mockApi } from './helpers'

// jsdom lacks visualViewport, which Vuetify's dialogs read to place themselves.
globalThis.visualViewport ??= Object.assign(new EventTarget(), {
  width: 1024,
  height: 768,
  offsetLeft: 0,
  offsetTop: 0,
  scale: 1,
})

const today = hotelToday()
const ROOM = {
  id: 7,
  number: '204',
  floor: 2,
  room_type: 1,
  room_type_name: 'Garden Queen',
  is_active: true,
}
const ROOMS = 'GET /api/rooms/'
const BLOCKS = 'GET /api/rooms/7/blocks/'
const REPAINT = {
  id: 5,
  room: 7,
  start_date: addDays(today, 10),
  end_date: addDays(today, 13),
  reason: 'Repainting',
}

let wrapper
let queryClient

/** Mount the Rooms page and open room 204's blocks dialog. */
async function openBlocks() {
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
  await wrapper.get('[data-test="block-dates"]').trigger('click')
  await flushPromises()
}

/** Dialogs render at the end of the page, outside the component. */
function inPage(selector) {
  return document.body.querySelector(selector)
}

function dialogText() {
  return inPage('[data-test="blocks-dialog"]').textContent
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

function blockRows() {
  return [...document.body.querySelectorAll('[data-test="block-row"]')].map(
    (row) => row.textContent,
  )
}

function sent(api, method) {
  const call = api.mock.calls.find(([, options]) => options?.method === method)
  return call && [call[0], call[1].body && JSON.parse(call[1].body)]
}

describe('Block dates for a room', () => {
  afterEach(() => {
    wrapper?.unmount()
    queryClient?.clear()
    vi.unstubAllGlobals()
  })

  it("lists the room's blocks with their nights and reason", async () => {
    mockApi({ [ROOMS]: () => json(200, [ROOM]), [BLOCKS]: () => json(200, [REPAINT]) })
    await openBlocks()

    expect(dialogText()).toContain('Block dates for room 204')
    expect(blockRows()).toHaveLength(1)
    expect(blockRows()[0]).toContain(
      `${formatDate(REPAINT.start_date)} to ${formatDate(REPAINT.end_date)} (3 nights)`,
    )
    expect(blockRows()[0]).toContain('Repainting')
  })

  it('says when the room has no blocks', async () => {
    mockApi({ [ROOMS]: () => json(200, [ROOM]), [BLOCKS]: () => json(200, []) })
    await openBlocks()
    expect(inPage('[data-test="no-blocks"]').textContent).toContain('No blocks.')
  })

  it('offers to try again when the blocks fail to load', async () => {
    const replies = [json(500, {}), json(200, [REPAINT])]
    mockApi({ [ROOMS]: () => json(200, [ROOM]), [BLOCKS]: () => replies.shift() })
    await openBlocks()
    expect(dialogText()).toContain('Something went wrong')
    await click('[data-test="retry-blocks"]')
    expect(blockRows()).toHaveLength(1)
  })

  it('adds a block and lists it', async () => {
    let list = []
    const api = mockApi({
      [ROOMS]: () => json(200, [ROOM]),
      [BLOCKS]: () => json(200, list),
      'POST /api/rooms/7/blocks/': (options) => {
        list = [{ id: 6, room: 7, ...JSON.parse(options.body) }]
        return json(201, list[0])
      },
    })
    await openBlocks()
    await type('block-start', addDays(today, 3))
    await type('block-end', addDays(today, 5))
    await type('block-reason', '  New carpet ')
    await click('[data-test="add-block"]')

    expect(sent(api, 'POST')).toEqual([
      '/api/rooms/7/blocks/',
      { start_date: addDays(today, 3), end_date: addDays(today, 5), reason: 'New carpet' },
    ])
    expect(blockRows()).toHaveLength(1)
    expect(inPage('[data-test="blocks-notice"]').textContent).toContain('Room 204 is closed')
    expect(inPage('[data-test="block-start"] input').value).toBe('')
  })

  it('checks the dates before sending anything', async () => {
    const api = mockApi({ [ROOMS]: () => json(200, [ROOM]), [BLOCKS]: () => json(200, []) })
    await openBlocks()

    await click('[data-test="add-block"]')
    expect(dialogText()).toContain('Choose the first closed night.')
    expect(dialogText()).toContain('Choose the date it reopens.')

    await type('block-start', addDays(today, -1))
    await type('block-end', addDays(today, 2))
    await click('[data-test="add-block"]')
    expect(dialogText()).toContain("The start date can't be in the past.")

    await type('block-start', addDays(today, 4))
    await type('block-end', addDays(today, 4))
    await click('[data-test="add-block"]')
    expect(dialogText()).toContain('The end date must be after the start date.')

    expect(api.mock.calls.some(([, options]) => options?.method === 'POST')).toBe(false)
  })

  it('explains why dates with a booking were refused', async () => {
    mockApi({
      [ROOMS]: () => json(200, [ROOM]),
      [BLOCKS]: () => json(200, []),
      'POST /api/rooms/7/blocks/': () =>
        json(400, {
          error: {
            code: 'validation_error',
            message: 'Room 204 has a held or confirmed reservation in that period.',
          },
        }),
    })
    await openBlocks()
    await type('block-start', addDays(today, 3))
    await type('block-end', addDays(today, 5))
    await click('[data-test="add-block"]')

    expect(dialogText()).toContain('Room 204 has a held or confirmed reservation in that period.')
    expect(inPage('[data-test="block-start"] input').value).toBe(addDays(today, 3))
  })

  it('removes a block', async () => {
    let list = [REPAINT]
    const api = mockApi({
      [ROOMS]: () => json(200, [ROOM]),
      [BLOCKS]: () => json(200, list),
      'DELETE /api/rooms/7/blocks/5/': () => {
        list = []
        return new Response(null, { status: 204 })
      },
    })
    await openBlocks()
    await click('[data-test="remove-block"]')

    expect(sent(api, 'DELETE')[0]).toBe('/api/rooms/7/blocks/5/')
    expect(inPage('[data-test="no-blocks"]')).not.toBeNull()
    expect(inPage('[data-test="blocks-notice"]').textContent).toContain('Room 204 can be booked')
  })
})
