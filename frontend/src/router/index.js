import { createRouter, createWebHistory } from 'vue-router'

import { reservationRoutes } from './reservationRoutes'
import HomeView from '@/views/HomeView.vue'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [{ path: '/', name: 'home', component: HomeView }, ...reservationRoutes]
})

export default router
