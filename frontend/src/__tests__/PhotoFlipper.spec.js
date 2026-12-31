import { afterEach, describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { createVuetify } from 'vuetify'

import PhotoFlipper from '@/components/PhotoFlipper.vue'

const PHOTOS = [
  { url: '/pool-1.jpg', alt: 'The pool at noon' },
  { url: '/pool-2.jpg', alt: 'Loungers by the pool' },
  { url: '/pool-3.jpg', alt: 'The pool at night' },
]

let wrapper

function mountFlipper(photos) {
  wrapper = mount(PhotoFlipper, {
    props: { photos, name: 'Swimming pool', icon: 'mdi-pool' },
    global: { plugins: [createVuetify()] },
  })
}

const shown = () => wrapper.find('img').attributes('src')
const position = () => wrapper.find('[data-test="photo-position"]').text()
const next = () => wrapper.find('[data-test="next-photo"]')
const previous = () => wrapper.find('[data-test="previous-photo"]')

describe('PhotoFlipper', () => {
  afterEach(() => wrapper?.unmount())

  it('flips forward and back, wrapping around at the ends', async () => {
    mountFlipper(PHOTOS)
    expect(shown()).toBe('/pool-1.jpg')
    expect(wrapper.find('img').attributes('alt')).toBe('The pool at noon')
    expect(position()).toBe('1 of 3')

    await next().trigger('click')
    expect(shown()).toBe('/pool-2.jpg')
    expect(wrapper.find('img').attributes('alt')).toBe('Loungers by the pool')
    expect(position()).toBe('2 of 3')

    await previous().trigger('click')
    await previous().trigger('click')
    expect(shown()).toBe('/pool-3.jpg')

    await next().trigger('click')
    expect(shown()).toBe('/pool-1.jpg')
  })

  it('names the place on its buttons', () => {
    mountFlipper(PHOTOS)
    expect(next().attributes('aria-label')).toBe('Next photo of Swimming pool')
    expect(previous().attributes('aria-label')).toBe('Previous photo of Swimming pool')
  })

  it('has no buttons for a single photo', () => {
    mountFlipper(PHOTOS.slice(0, 1))
    expect(shown()).toBe('/pool-1.jpg')
    expect(next().exists()).toBe(false)
    expect(wrapper.find('[data-test="photo-position"]').exists()).toBe(false)
  })

  it('shows the icon until there are photos', () => {
    mountFlipper([])
    expect(wrapper.find('img').exists()).toBe(false)
    expect(wrapper.find('[data-test="photo-placeholder"]').exists()).toBe(true)
    expect(next().exists()).toBe(false)
  })

  it('shows the icon for a photo that fails, and can still flip past it', async () => {
    mountFlipper(PHOTOS)
    await wrapper.find('img').trigger('error')
    expect(wrapper.find('[data-test="photo-placeholder"]').exists()).toBe(true)
    await next().trigger('click')
    expect(shown()).toBe('/pool-2.jpg')
    await previous().trigger('click')
    expect(wrapper.find('[data-test="photo-placeholder"]').exists()).toBe(true)
  })

  it('stays on a real photo when the list gets shorter', async () => {
    mountFlipper(PHOTOS)
    await previous().trigger('click')
    await wrapper.setProps({ photos: PHOTOS.slice(0, 2) })
    expect(shown()).toBe('/pool-1.jpg')
  })
})
