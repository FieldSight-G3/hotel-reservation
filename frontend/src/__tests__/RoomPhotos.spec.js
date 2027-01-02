import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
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

const ROOM = {
  id: 7,
  number: '204',
  floor: 2,
  room_type: 1,
  room_type_name: 'Garden Queen',
  is_active: true,
}
const TYPES = [
  { id: 1, name: 'Garden Queen', max_guests: 2, nightly_price: '129.00', amenities: [] },
]
const BED = { id: 1, room: 7, url: '/api/media/rooms/bed.jpg', alt_text: 'Queen bed' }
const BATH = { id: 2, room: 7, url: '/api/media/rooms/bath.jpg', alt_text: 'Walk-in shower' }
const BASE = {
  'GET /api/rooms/': () => json(200, [ROOM]),
  'GET /api/room-types/': () => json(200, TYPES),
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

async function openEdit() {
  await mountView()
  await wrapper.get('[data-test="edit"]').trigger('click')
  await flushPromises()
}

async function openAdd() {
  await mountView()
  await wrapper.get('[data-test="add-room"]').trigger('click')
  await flushPromises()
}

/** Dialogs render at the end of the page, outside the component. */
function inPage(selector) {
  return document.body.querySelector(selector)
}

function dialogText() {
  return inPage('[data-test="room-dialog"]').textContent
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

/** Pick a file in the photo field, as the browser's file picker would. */
async function choosePhoto(file) {
  const input = inPage('[data-test="photo-file"] input[type="file"]')
  Object.defineProperty(input, 'files', { value: [file], configurable: true })
  input.dispatchEvent(new Event('change'))
  await flushPromises()
}

function jpeg(name = 'bed.jpg', bytes = 100) {
  return new File([new Uint8Array(bytes)], name, { type: 'image/jpeg' })
}

async function addPhoto(file, description) {
  await choosePhoto(file)
  await type('photo-alt', description)
  await click('[data-test="add-photo"]')
}

function photos() {
  return [...document.body.querySelectorAll('[data-test="photo"] img')].map((img) => [
    img.getAttribute('src'),
    img.getAttribute('alt'),
  ])
}

function uploads(api) {
  return api.mock.calls
    .filter(([path, options]) => options?.method === 'POST' && path.endsWith('/images/'))
    .map(([path, options]) => [path, options.body.get('image').name, options.body.get('alt_text')])
}

describe('Room photos', () => {
  beforeEach(() => {
    URL.createObjectURL = vi.fn((file) => `blob:${file.name}`)
    URL.revokeObjectURL = vi.fn()
  })

  afterEach(() => {
    wrapper?.unmount()
    queryClient?.clear()
    vi.unstubAllGlobals()
  })

  it("shows a room's photos with the first as the cover", async () => {
    mockApi({ ...BASE, 'GET /api/rooms/7/images/': () => json(200, [BED, BATH]) })
    await openEdit()

    expect(photos()).toEqual([
      ['/api/media/rooms/bed.jpg', 'Queen bed'],
      ['/api/media/rooms/bath.jpg', 'Walk-in shower'],
    ])
    expect(inPage('[data-test="photo"]').textContent).toContain('Cover')
    expect(dialogText()).toContain('Photo changes are saved right away.')
  })

  it('uploads a photo of a saved room straight away', async () => {
    let list = []
    const api = mockApi({
      ...BASE,
      'GET /api/rooms/7/images/': () => json(200, list),
      'POST /api/rooms/7/images/': (options) => {
        list = [{ ...BED, alt_text: options.body.get('alt_text') }]
        return json(201, list[0])
      },
    })
    await openEdit()
    await addPhoto(jpeg(), '  Queen bed by the window ')

    expect(uploads(api)).toEqual([['/api/rooms/7/images/', 'bed.jpg', 'Queen bed by the window']])
    const post = api.mock.calls.find(([, options]) => options?.method === 'POST')
    expect(post[1].headers.has('Content-Type')).toBe(false)
    expect(photos()).toEqual([['/api/media/rooms/bed.jpg', 'Queen bed by the window']])
    expect(inPage('[data-test="photo-alt"] input').value).toBe('')
  })

  it('checks the photo before uploading it', async () => {
    const api = mockApi({ ...BASE, 'GET /api/rooms/7/images/': () => json(200, []) })
    await openEdit()

    await click('[data-test="add-photo"]')
    expect(dialogText()).toContain('Choose a photo.')
    expect(dialogText()).toContain("Describe the photo for guests who can't see it.")

    await addPhoto(new File(['x'], 'plan.pdf', { type: 'application/pdf' }), 'Floor plan')
    expect(dialogText()).toContain('Choose a JPEG, PNG or WebP photo.')

    await addPhoto(jpeg('huge.jpg', 5 * 1024 * 1024 + 1), 'Huge')
    expect(dialogText()).toContain('The photo must be 5 MB or smaller.')

    expect(uploads(api)).toEqual([])
  })

  it("shows the server's reason under the photo field", async () => {
    mockApi({
      ...BASE,
      'GET /api/rooms/7/images/': () => json(200, []),
      'POST /api/rooms/7/images/': () =>
        json(400, {
          error: {
            code: 'validation_error',
            message: 'Please check the highlighted fields.',
            fields: { image: ['Upload a JPEG, PNG or WebP photo.'] },
          },
        }),
    })
    await openEdit()
    await addPhoto(jpeg(), 'Queen bed')

    const field = inPage('[data-test="photo-file"]').closest('.v-input')
    expect(field.textContent).toContain('Upload a JPEG, PNG or WebP photo.')
  })

  it('removes a photo', async () => {
    let list = [BED, BATH]
    const api = mockApi({
      ...BASE,
      'GET /api/rooms/7/images/': () => json(200, list),
      'DELETE /api/rooms/7/images/1/': () => {
        list = [BATH]
        return new Response(null, { status: 204 })
      },
    })
    await openEdit()
    await click('[data-test="remove-photo"]')

    expect(api.mock.calls.some(([path]) => path === '/api/rooms/7/images/1/')).toBe(true)
    expect(photos()).toEqual([['/api/media/rooms/bath.jpg', 'Walk-in shower']])
  })

  it('stops at 10 photos', async () => {
    const ten = Array.from({ length: 10 }, (_, i) => ({ ...BED, id: i + 1 }))
    mockApi({ ...BASE, 'GET /api/rooms/7/images/': () => json(200, ten) })
    await openEdit()
    expect(inPage('[data-test="photos-full"]')).not.toBeNull()
    expect(inPage('[data-test="add-photo"]')).toBeNull()
  })

  it('uploads the photos chosen for a new room once it is added', async () => {
    const api = mockApi({
      ...BASE,
      'POST /api/rooms/': (options) => json(201, { ...ROOM, id: 9, ...JSON.parse(options.body) }),
      'POST /api/rooms/9/images/': () => json(201, BED),
    })
    await openAdd()
    await addPhoto(jpeg('bed.jpg'), 'Queen bed')
    await addPhoto(jpeg('bath.jpg'), 'Walk-in shower')
    expect(photos()).toEqual([
      ['blob:bed.jpg', 'Queen bed'],
      ['blob:bath.jpg', 'Walk-in shower'],
    ])
    expect(uploads(api)).toEqual([])

    await type('room-number', '402')
    await type('room-floor', '4')
    wrapper
      .findAllComponents({ name: 'VSelect' })
      .find((select) => select.vm.$attrs['data-test'] === 'room-type')
      .vm.$emit('update:modelValue', 1)
    await flushPromises()
    await click('[data-test="save-room"]')

    expect(uploads(api)).toEqual([
      ['/api/rooms/9/images/', 'bed.jpg', 'Queen bed'],
      ['/api/rooms/9/images/', 'bath.jpg', 'Walk-in shower'],
    ])
    expect(inPage('[data-test="room-dialog"]')).toBeNull()
    expect(wrapper.get('[data-test="notice"]').text()).toContain('Room 402 added.')
  })

  it('keeps the dialog open when a new room’s photo fails to upload', async () => {
    mockApi({
      ...BASE,
      'POST /api/rooms/': (options) => json(201, { ...ROOM, id: 9, ...JSON.parse(options.body) }),
      'GET /api/rooms/9/images/': () => json(200, []),
      'POST /api/rooms/9/images/': () =>
        json(400, {
          error: {
            code: 'validation_error',
            message: 'Please check the highlighted fields.',
            fields: { image: ['The photo must be 5 MB or smaller.'] },
          },
        }),
    })
    await openAdd()
    await addPhoto(jpeg('bed.jpg'), 'Queen bed')
    await type('room-number', '402')
    await type('room-floor', '4')
    wrapper
      .findAllComponents({ name: 'VSelect' })
      .find((select) => select.vm.$attrs['data-test'] === 'room-type')
      .vm.$emit('update:modelValue', 1)
    await flushPromises()
    await click('[data-test="save-room"]')

    expect(dialogText()).toContain("Room 402 was added, but these photos weren't uploaded.")
    expect(dialogText()).toContain('bed.jpg: The photo must be 5 MB or smaller.')
    expect(dialogText()).toContain('Edit room 402')
  })
})
