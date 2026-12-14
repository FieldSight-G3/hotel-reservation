import { createRouter, createWebHistory } from 'vue-router'

import HomeView from '@/views/HomeView.vue'
import ModifyReservationView from '@/views/ModifyReservationView.vue'
import MyReservationsView from '@/views/MyReservationsView.vue'

const myReservationsRoute = {
  path: '/account/reservations',
  name: 'my-reservations',
  component: MyReservationsView,
  meta: { requiresAuth: true }
}

const modifyReservationRoute = {
  path: '/account/reservations/:id/modify',
  name: 'modify-reservation',
  component: ModifyReservationView,
  meta: { requiresAuth: true }
}

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [{ path: '/', name: 'home', component: HomeView }, myReservationsRoute, modifyReservationRoute]
})

export default router
