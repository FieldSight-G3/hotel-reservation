export const reservationRoutes = [
  {
    path: '/account/reservations',
    name: 'my-reservations',
    component: () => import('@/views/MyReservationsView.vue'),
    meta: { requiresAuth: true, title: 'My reservations' },
  },
  {
    path: '/account/reservations/:id/modify',
    name: 'modify-reservation',
    component: () => import('@/views/ModifyReservationView.vue'),
    meta: { requiresAuth: true, title: 'Change reservation' },
  },
]
