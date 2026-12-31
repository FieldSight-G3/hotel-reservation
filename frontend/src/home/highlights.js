/**
 * Reasons to stay, shown with photos on the home page.
 *
 * To add a photo, put the file in its folder in `src/assets/home/`, import it here, and add
 * `{ url: theImport, alt: 'What the photo shows' }` to `photos`. Guests flip through them in
 * this order. Until there is one, the card shows its icon.
 * @module home/highlights
 */
import restaurantTables from '@/assets/home/restaurant/restaurant_2_table_1.png'
import restaurantKitchen from '@/assets/home/restaurant/restaurant_4_kitchen.png'
import restaurantMeal from '@/assets/home/restaurant/restaurant_5_meal.png'

/**
 * @typedef {object} Highlight
 * @property {string} title The amenity.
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
    photos: [],
  },
  {
    title: 'Swimming pool',
    line: 'Take a dip between deadlines. The laptop stays dry upstairs.',
    icon: 'mdi-pool',
    photos: [],
  },
  {
    title: 'Restaurant',
    line: 'Good food downstairs, so dinner is one less thing to plan.',
    icon: 'mdi-silverware-fork-knife',
    photos: [
      { url: restaurantTables, alt: 'Guests dining by candlelight in The Willow Room' },
      { url: restaurantKitchen, alt: 'Chefs cooking behind the counter of the open kitchen' },
      { url: restaurantMeal, alt: 'A table set with steak, soup, salad, bread, cake and wine' },
    ],
  },
  {
    title: 'Gym',
    line: 'Keep your routine running while you travel.',
    icon: 'mdi-dumbbell',
    photos: [],
  },
  {
    title: 'Office space',
    line: 'A proper place to work, so your room can stay a place to rest.',
    icon: 'mdi-desk',
    photos: [],
  },
]
