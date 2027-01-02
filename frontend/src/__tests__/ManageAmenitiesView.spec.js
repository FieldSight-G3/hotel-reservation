import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { createVuetify } from 'vuetify'

import ManageAmenitiesView from '@/views/manage/ManageAmenitiesView.vue'
import { manageRoutes } from '@/router/manageRoutes'
import { json, mockApi } from './helpers'

// jsdom lacks visualViewport, which Vuetify's dialogs read to place themselves.
globalThis.visualViewport ??= Object.assign(new EventTarget(), {
  width: 1024,
  height: 768,
  offsetLeft: 0,
  offsetTop: 0,
  scale: 1,
})

const LIST = 'GET /api/amenities/'
const WIFI = { id: 1, name: 'Wi-Fi' }
const POOL = { id: 2, name: 'Pool' }

let wrapper
let queryClient

async function mountView() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'home', component: { template: '<div />' } },
      { path: '/manage/amenities', name: 'manage-amenities', component: ManageAmenitiesView },
      { path: '/manage/room-types', name: 'manage-room-types', component: { template: '<div />' } },
      { path: '/manage/rooms', name: 'manage-rooms', component: { template: '<div />' } },
    ],
  })
  await router.push('/manage/amenities')
  await router.isReady()
  queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  wrapper = mount(ManageAmenitiesView, {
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

async function typeName(value) {
  const input = inPage('[data-test="amenity-name"] input')
  input.value = value
  input.dispatchEvent(new Event('input'))
  await flushPromises()
}

function rows() {
  return wrapper.findAll('[data-test="amenity-row"]').map((row) => row.find('td').text())
}

describe('ManageAmenitiesView', () => {
  afterEach(() => {
    wrapper?.unmount()
    queryClient?.clear()
    vi.unstubAllGlobals()
  })

  it('lists the amenities', async () => {
    mockApi({ [LIST]: () => json(200, [POOL, WIFI]) })
    await mountView()
    expect(rows()).toEqual(['Pool', 'Wi-Fi'])
  })

  it('says when there are no amenities yet', async () => {
    mockApi({ [LIST]: () => json(200, []) })
    await mountView()
    expect(wrapper.get('[data-test="empty"]').text()).toBe('No amenities yet.')
  })

  it('offers to try again when the list fails to load', async () => {
    const replies = [json(500, {}), json(200, [WIFI])]
    mockApi({ [LIST]: () => replies.shift() })
    await mountView()
    expect(wrapper.get('[role="alert"]').text()).toContain('Something went wrong')
    await wrapper.get('[data-test="retry-load"]').trigger('click')
    await flushPromises()
    expect(rows()).toEqual(['Wi-Fi'])
  })

  it('adds an amenity and reloads the list', async () => {
    let list = [WIFI]
    const api = mockApi({
      [LIST]: () => json(200, list),
      'POST /api/amenities/': (options) => {
        list = [{ id: 3, ...JSON.parse(options.body) }, WIFI]
        return json(201, list[0])
      },
    })
    await mountView()
    await wrapper.get('[data-test="add-amenity"]').trigger('click')
    await flushPromises()
    await typeName('  Rooftop access ')
    await click('[data-test="save-amenity"]')

    const post = api.mock.calls.find(([, options]) => options?.method === 'POST')
    expect(JSON.parse(post[1].body)).toEqual({ name: 'Rooftop access' })
    expect(inPage('[data-test="amenity-dialog"]')).toBeNull()
    expect(rows()).toEqual(['Rooftop access', 'Wi-Fi'])
    expect(wrapper.get('[data-test="notice"]').text()).toContain('Rooftop access added.')
  })

  it('renames an amenity', async () => {
    const api = mockApi({
      [LIST]: () => json(200, [WIFI]),
      'PATCH /api/amenities/1/': () => json(200, { id: 1, name: 'Free Wi-Fi' }),
    })
    await mountView()
    await wrapper.get('[data-test="rename"]').trigger('click')
    await flushPromises()
    expect(inPage('[data-test="amenity-name"] input').value).toBe('Wi-Fi')
    await typeName('Free Wi-Fi')
    await click('[data-test="save-amenity"]')

    const patch = api.mock.calls.find(([, options]) => options?.method === 'PATCH')
    expect(JSON.parse(patch[1].body)).toEqual({ name: 'Free Wi-Fi' })
    expect(wrapper.get('[data-test="notice"]').text()).toContain('Free Wi-Fi saved.')
  })

  it('shows a duplicate name under the field', async () => {
    mockApi({
      [LIST]: () => json(200, [WIFI]),
      'POST /api/amenities/': () =>
        json(400, {
          error: {
            code: 'validation_error',
            message: 'Please check the highlighted fields.',
            fields: { name: ['amenity with this name already exists.'] },
          },
        }),
    })
    await mountView()
    await wrapper.get('[data-test="add-amenity"]').trigger('click')
    await flushPromises()
    await typeName('Wi-Fi')
    await click('[data-test="save-amenity"]')

    const dialog = inPage('[data-test="amenity-dialog"]')
    expect(dialog.textContent).toContain('amenity with this name already exists.')
    expect(dialog.querySelector('.v-alert')).toBeNull()
  })

  it('asks for a name before sending anything', async () => {
    const api = mockApi({ [LIST]: () => json(200, []) })
    await mountView()
    await wrapper.get('[data-test="add-amenity"]').trigger('click')
    await flushPromises()
    await typeName('   ')
    await click('[data-test="save-amenity"]')
    expect(inPage('[data-test="amenity-dialog"]').textContent).toContain('Enter a name.')
    expect(api).toHaveBeenCalledOnce()
  })

  it('deletes an amenity only after confirming', async () => {
    let list = [POOL, WIFI]
    const api = mockApi({
      [LIST]: () => json(200, list),
      'DELETE /api/amenities/2/': () => {
        list = [WIFI]
        return new Response(null, { status: 204 })
      },
    })
    await mountView()
    await wrapper.findAll('[data-test="delete"]')[0].trigger('click')
    await flushPromises()
    expect(inPage('[data-test="delete-dialog"]').textContent).toContain('Delete Pool?')
    expect(api.mock.calls.some(([, options]) => options?.method === 'DELETE')).toBe(false)

    await click('[data-test="confirm-delete"]')
    expect(api.mock.calls.some(([, options]) => options?.method === 'DELETE')).toBe(true)
    expect(rows()).toEqual(['Wi-Fi'])
    expect(wrapper.get('[data-test="notice"]').text()).toContain('Pool deleted.')
  })
})

describe('manage routes', () => {
  it('are for Managers and Admins only', () => {
    for (const route of manageRoutes) expect(route.meta.role).toBe('Manager')
  })
})
