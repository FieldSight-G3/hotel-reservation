import { createRouter, createWebHistory } from 'vue-router'

import { reservationRoutes } from './reservationRoutes'
import HomeView from '@/views/HomeView.vue'
import { useSessionStore } from '@/stores/session'
import { bookingRoutes } from './bookingRoutes'
import { createAuthGuard } from './guards'
import { manageRoutes } from './manageRoutes'

/**
 * App routes. Protect a page with `meta: { requiresAuth: true }` or
 * `meta: { role: 'Manager' }` (see `./guards.js`).
 * @type {import('vue-router').RouteRecordRaw[]}
 */
export const routes = [
  { path: '/', name: 'home', component: HomeView, meta: { title: 'Home' } },
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/auth/LoginView.vue'),
    meta: { guestOnly: true, title: 'Sign in' },
  },
  {
    path: '/register',
    name: 'register',
    component: () => import('@/views/auth/RegisterView.vue'),
    meta: { guestOnly: true, title: 'Create account' },
  },
  {
    path: '/auth/callback',
    name: 'auth-callback',
    component: () => import('@/views/auth/AuthCallbackView.vue'),
    meta: { title: 'Signing in' },
  },
  {
    path: '/auth/provider-signup',
    name: 'provider-signup',
    component: () => import('@/views/auth/ProviderSignupView.vue'),
    meta: { title: 'Finish signing in' },
  },
  {
    path: '/profile',
    name: 'profile',
    component: () => import('@/views/ProfileView.vue'),
    meta: { requiresAuth: true, title: 'My profile' },
  },
  ...bookingRoutes,
  {
    path: '/forbidden',
    name: 'forbidden',
    component: () => import('@/views/ForbiddenView.vue'),
    meta: { title: 'No access' },
  },
  ...reservationRoutes,
  ...manageRoutes,
  {
    path: '/:pathMatch(.*)*',
    name: 'not-found',
    component: () => import('@/views/NotFoundView.vue'),
    meta: { title: 'Not found' },
  },
]

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
})

router.beforeEach(createAuthGuard(() => useSessionStore()))
router.afterEach((to) => {
  document.title = to.meta.title ? `${to.meta.title} · Willow` : 'Willow'
})

export default router
