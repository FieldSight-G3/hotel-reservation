<script setup>
/**
 * App shell: top bar with navigation and account menu, a slide-out menu on
 * small screens, and the routed page.
 */
import { computed, ref } from 'vue'
import { RouterView, useRouter } from 'vue-router'
import { useQueryClient } from '@tanstack/vue-query'

import { useSessionStore } from '@/stores/session'

const session = useSessionStore()
const router = useRouter()
const queryClient = useQueryClient()
const drawer = ref(false)

/**
 * Navigation links. Add `role` to show a link only to that role and above;
 * the route itself must also carry `meta.role`.
 */
const links = [
  { title: 'Home', icon: 'mdi-home-outline', to: { name: 'home' } },
  { title: 'Book a room', icon: 'mdi-calendar-check-outline', to: { name: 'booking' } },
  { title: 'My profile', icon: 'mdi-account-outline', to: { name: 'profile' }, auth: true },
  { title: 'Manage', icon: 'mdi-cog-outline', to: { name: 'manage-room-types' }, role: 'Manager' },
]

const visibleLinks = computed(() =>
  links.filter(
    (link) => (!link.auth || session.isAuthenticated) && (!link.role || session.hasRole(link.role)),
  ),
)

const displayName = computed(() => {
  const user = session.user
  if (!user) return ''
  return [user.first_name, user.last_name].filter(Boolean).join(' ') || user.email
})

async function signOut() {
  await session.logout()
  queryClient.clear()
  await router.push({ name: 'home' })
}
</script>

<template>
  <v-app>
    <v-app-bar color="surface" border="b" flat>
      <v-app-bar-nav-icon class="d-md-none" aria-label="Open menu" @click="drawer = !drawer" />
      <v-app-bar-title>
        <router-link
          :to="{ name: 'home' }"
          class="d-inline-flex align-center text-primary text-decoration-none font-weight-bold"
          aria-label="Willow home"
        >
          <v-icon icon="mdi-leaf" size="small" class="mr-1" />
          Willow
        </router-link>
      </v-app-bar-title>

      <div class="d-none d-md-flex">
        <v-btn v-for="link in visibleLinks" :key="link.title" :to="link.to" variant="text">
          {{ link.title }}
        </v-btn>
      </div>

      <template v-if="session.isAuthenticated">
        <v-menu>
          <template #activator="{ props }">
            <v-btn v-bind="props" prepend-icon="mdi-account-circle" data-test="account-menu">
              <span class="d-none d-sm-inline">{{ displayName }}</span>
            </v-btn>
          </template>
          <v-list density="compact">
            <v-list-item :subtitle="session.role" :title="session.user.email" />
            <v-divider />
            <v-list-item
              prepend-icon="mdi-calendar-check"
              title="My reservations"
              :to="{ name: 'my-reservations' }"
            />
            <v-list-item
              prepend-icon="mdi-account-outline"
              title="My profile"
              :to="{ name: 'profile' }"
            />
            <v-list-item prepend-icon="mdi-logout" title="Sign out" @click="signOut" />
          </v-list>
        </v-menu>
      </template>
      <v-btn v-else-if="session.ready" :to="{ name: 'login' }" variant="outlined" class="mr-2">
        Sign in
      </v-btn>
    </v-app-bar>

    <v-navigation-drawer v-model="drawer" temporary>
      <v-list nav>
        <v-list-item
          v-for="link in visibleLinks"
          :key="link.title"
          :prepend-icon="link.icon"
          :title="link.title"
          :to="link.to"
          @click="drawer = false"
        />
      </v-list>
    </v-navigation-drawer>

    <v-main>
      <v-container class="py-6">
        <RouterView />
      </v-container>
    </v-main>
  </v-app>
</template>
