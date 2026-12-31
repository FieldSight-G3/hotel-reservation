import { describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { createVuetify } from 'vuetify'

import HomeView from '@/views/HomeView.vue'
import { addDays, hotelToday } from '@/utils/format'

const CHECK_IN = addDays(hotelToday(), 5)
const CHECK_OUT = addDays(hotelToday(), 7)

async function mountHome() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'home', component: HomeView },
      { path: '/book', name: 'booking', component: { template: '<div />' } },
    ],
  })
  await router.push('/')
  await router.isReady()
  const wrapper = mount(HomeView, { global: { plugins: [router, createVuetify()] } })
  return { router, wrapper }
}

describe('HomeView', () => {
  it('says why to stay, one card per highlight', async () => {
    const { wrapper } = await mountHome()
    const cards = wrapper.findAll('[data-test="highlight"]')
    expect(cards.map((card) => card.find('h3').text())).toEqual([
      'Rooftop bar',
      'Swimming pool',
      'Restaurant',
      'Gym',
      'Office space',
    ])
    expect(cards[0].text()).toContain('Push your last commit')
    // Photos alternate sides down the page.
    expect(cards.map((card) => card.classes('reversed'))).toEqual([false, true, false, true, false])
  })

  it('flips through the restaurant photos, each with a description', async () => {
    const { wrapper } = await mountHome()
    const card = wrapper.findAll('[data-test="highlight"]')[2]
    expect(card.find('[data-test="photo-position"]').text()).toBe('1 of 3')
    const descriptions = new Set()
    for (let photo = 0; photo < 3; photo += 1) {
      descriptions.add(card.find('img').attributes('alt'))
      await card.find('[data-test="next-photo"]').trigger('click')
    }
    expect(descriptions.size).toBe(3)
    expect(descriptions).not.toContain('')
  })

  it('searches straight to the room step with the stay in the URL', async () => {
    const { router, wrapper } = await mountHome()
    await wrapper.find('[data-test="check-in"] input').setValue(CHECK_IN)
    await wrapper.find('[data-test="check-out"] input').setValue(CHECK_OUT)
    wrapper.findComponent({ name: 'VSelect' }).vm.$emit('update:modelValue', 3)
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(router.currentRoute.value.name).toBe('booking')
    expect(router.currentRoute.value.query).toEqual({
      check_in: CHECK_IN,
      check_out: CHECK_OUT,
      guests: '3',
      step: 'room',
    })
  })

  it('stays put and explains what is missing', async () => {
    const { router, wrapper } = await mountHome()
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(router.currentRoute.value.name).toBe('home')
    expect(wrapper.text()).toContain('Choose a check-in date.')
    expect(wrapper.text()).toContain('Choose a check-out date.')
  })

  it('rejects a check-out before check-in', async () => {
    const { router, wrapper } = await mountHome()
    await wrapper.find('[data-test="check-in"] input').setValue(CHECK_OUT)
    await wrapper.find('[data-test="check-out"] input').setValue(CHECK_IN)
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(router.currentRoute.value.name).toBe('home')
    expect(wrapper.text()).toContain('Check-out must be after check-in.')
  })
})
