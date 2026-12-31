/**
 * Reasons to stay, shown with photos on the home page.
 *
 * To add a photo, put the file in its folder in `src/assets/home/`, import it here, and add
 * `{ url: theImport, alt: 'What the photo shows' }` to `photos`. Guests flip through them in
 * this order. Until there is one, the card shows its icon.
 * @module home/highlights
 */
import gymMorning from '@/assets/home/gym/gym_1_morning.png'
import gymAfternoon from '@/assets/home/gym/gym_2_afternoon.png'
import gymWeights from '@/assets/home/gym/gym_3_weights.png'
import officeDay from '@/assets/home/office/office_1_day.png'
import officeSunset from '@/assets/home/office/office_2_sunset.png'
import poolDay from '@/assets/home/pool/pool_1_day.png'
import poolSunset from '@/assets/home/pool/pool_2_sunset.png'
import poolNight from '@/assets/home/pool/pool_3_night.png'
import restaurantTables from '@/assets/home/restaurant/restaurant_2_table_1.png'
import restaurantKitchen from '@/assets/home/restaurant/restaurant_4_kitchen.png'
import restaurantMeal from '@/assets/home/restaurant/restaurant_5_meal.png'
import rooftopDay from '@/assets/home/rooftop-bar/rooftop_bar_1_day.png'
import rooftopSunset from '@/assets/home/rooftop-bar/rooftop_bar_2_sunset.png'
import rooftopNight from '@/assets/home/rooftop-bar/rooftop_bar_3_night.png'

/**
 * @typedef {object} Highlight
 * @property {string} title The amenity, or its name if it has one.
 * @property {string} line Why it's a reason to stay.
 * @property {string} icon Shown when there are no photos.
 * @property {{url: string, alt: string}[]} photos Photos in order; `alt` is for screen readers.
 */

/** @type {Highlight[]} */
export const HIGHLIGHTS = [
  {
    title: 'Rooftop bar',
    line: 'Push your last commit, then watch the sun go down with a drink.',
    icon: 'mdi-glass-cocktail',
    photos: [
      { url: rooftopDay, alt: 'Guests with drinks at the open-air rooftop bar on a sunny day' },
      { url: rooftopSunset, alt: 'Guests chatting by the rooftop bar under an orange sunset' },
      { url: rooftopNight, alt: 'Guests dancing on a lit-up dance floor at the bar at night' },
    ],
  },
  {
    title: 'Swimming pool',
    line: 'Take a dip between deadlines. Just leave the laptop on the lounger.',
    icon: 'mdi-pool',
    photos: [
      { url: poolDay, alt: 'Guests playing volleyball in the pool while a lifeguard watches' },
      { url: poolSunset, alt: 'Guests swimming and relaxing on daybeds by the pool at sunset' },
      { url: poolNight, alt: 'Two guests in the hot tub beside the pool, with city lights behind' },
    ],
  },
  {
    title: 'The Willow Room',
    line: 'Our restaurant is right downstairs, so dinner is one less thing to plan.',
    icon: 'mdi-silverware-fork-knife',
    photos: [
      { url: restaurantTables, alt: 'Guests dining by candlelight in The Willow Room' },
      { url: restaurantKitchen, alt: 'Chefs cooking behind the counter of the open kitchen' },
      { url: restaurantMeal, alt: 'A table set with steak, soup, salad, bread, cake and wine' },
    ],
  },
  {
    title: 'Force Push Gym',
    line: 'Keep your routine running while you travel.',
    icon: 'mdi-dumbbell',
    photos: [
      { url: gymMorning, alt: 'Guests running, lifting weights and doing yoga in the morning' },
      { url: gymAfternoon, alt: 'Guests lifting dumbbells and sitting on yoga mats at sunset' },
      { url: gymWeights, alt: 'Five guests flexing in the mirror by the weight rack' },
    ],
  },
  {
    title: 'The Branch Office',
    line: 'Shared office space to work in, so your room can stay a place to rest.',
    icon: 'mdi-desk',
    photos: [
      { url: officeDay, alt: 'Guests working at shared desks and in a glass-walled room by day' },
      { url: officeSunset, alt: 'Guests meeting in a glass-walled room and working at sunset' },
    ],
  },
]
