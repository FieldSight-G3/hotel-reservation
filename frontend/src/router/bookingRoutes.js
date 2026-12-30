/**
 * Room and booking pages. A room's page and the first booking steps work signed
 * out; holding a room needs an account.
 * @type {import('vue-router').RouteRecordRaw[]}
 */
export const bookingRoutes = [
  {
    path: '/rooms/:id(\\d+)',
    name: 'room-detail',
    component: () => import('@/views/RoomDetailView.vue'),
    meta: { title: 'Room details' },
  },
  {
    path: '/book',
    name: 'booking',
    component: () => import('@/views/BookingView.vue'),
    meta: { title: 'Book a room' },
  },
  {
    path: '/book/hold/:id(\\d+)',
    name: 'booking-hold',
    component: () => import('@/views/BookingHoldView.vue'),
    meta: { requiresAuth: true, title: 'Your hold' },
  },
]
