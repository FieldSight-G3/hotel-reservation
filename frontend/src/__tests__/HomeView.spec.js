import { describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { createVuetify } from 'vuetify'

import { heroLogoVisible } from '@/composables/useHeroLogo'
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
  it('hides the banner logo from the start, and gives it back on leaving', async () => {
    heroLogoVisible.value = false
    const { wrapper } = await mountHome()
    expect(heroLogoVisible.value).toBe(true)
    wrapper.unmount()
    expect(heroLogoVisible.value).toBe(false)
  })

  it('says why to stay, one card per highlight', async () => {
    const { wrapper } = await mountHome()
    const cards = wrapper.findAll('[data-test="highlight"]')
    expect(cards.map((card) => card.find('h3').text())).toEqual([
      'Rooftop bar',
      'Swimming pool',
      'The Willow Room',
      'Force Push Gym',
      'The Branch Office',
    ])
    expect(cards[0].text()).toContain('Push your last commit')
    // Photos alternate sides down the page.
    expect(cards.map((card) => card.classes('reversed'))).toEqual([false, true, false, true, false])
  })

  it.each([
    ['Rooftop bar', 0, 3],
    ['Swimming pool', 1, 3],
    ['The Willow Room', 2, 3],
    ['Force Push Gym', 3, 3],
    ['The Branch Office', 4, 2],
  ])('flips through the %s photos, each with a description', async (_title, index, count) => {
    const { wrapper } = await mountHome()
    const card = wrapper.findAll('[data-test="highlight"]')[index]
    expect(card.find('[data-test="photo-position"]').text()).toBe(`1 of ${count}`)
    const descriptions = new Set()
    for (let photo = 0; photo < count; photo += 1) {
      descriptions.add(card.find('img').attributes('alt'))
      await card.find('[data-test="next-photo"]').trigger('click')
    }
    expect(descriptions.size).toBe(count)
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
