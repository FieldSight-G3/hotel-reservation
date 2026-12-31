import { afterEach, describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { createVuetify } from 'vuetify'

import HighlightCard from '@/components/HighlightCard.vue'

let wrapper

describe('HighlightCard', () => {
  afterEach(() => wrapper?.unmount())

  it('shows the title, the line and photos to flip through', async () => {
    const highlight = {
      title: 'Gym',
      line: 'Keep your routine running.',
      icon: 'mdi-dumbbell',
      photos: [
        { url: '/gym-1.jpg', alt: 'Weights' },
        { url: '/gym-2.jpg', alt: 'Treadmills' },
      ],
    }
    wrapper = mount(HighlightCard, {
      props: { highlight },
      global: { plugins: [createVuetify()] },
    })
    expect(wrapper.find('h3').text()).toBe('Gym')
    expect(wrapper.text()).toContain('Keep your routine running.')
    await wrapper.find('[aria-label="Next photo of Gym"]').trigger('click')
    expect(wrapper.find('img').attributes('alt')).toBe('Treadmills')
  })
})
