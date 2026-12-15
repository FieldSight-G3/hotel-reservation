<script setup>
/**
 * Where GitHub sign-in lands. allauth redirects here on success, and with
 * `?error=...` on failure or cancel.
 */
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { useSessionStore } from '@/stores/session'
import { safeNext } from '@/utils/errors'

const session = useSessionStore()
const route = useRoute()
const router = useRouter()
const error = ref('')

const ERROR_MESSAGES = {
  cancelled: 'GitHub sign-in was cancelled.',
  denied: 'GitHub sign-in was cancelled.',
}

onMounted(async () => {
  if (route.query.error) {
    error.value =
      ERROR_MESSAGES[route.query.error] ?? 'GitHub sign-in did not work. Please try again.'
    return
  }
  await session.refresh()
  const next = safeNext(route.query.next)
  if (session.isAuthenticated) {
    await router.replace(next)
  } else if (session.pendingProviderSignup) {
    await router.replace({ name: 'provider-signup', query: { next } })
  } else {
    error.value = 'GitHub sign-in did not work. Please try again.'
  }
})
</script>

<template>
  <v-row justify="center">
    <v-col cols="12" sm="8" md="6" lg="4">
      <v-card class="pa-4 text-center">
        <template v-if="error">
          <v-alert type="error" variant="tonal" class="mb-4" role="alert">{{ error }}</v-alert>
          <v-btn color="primary" :to="{ name: 'login' }">Back to sign in</v-btn>
        </template>
        <template v-else>
          <v-progress-circular indeterminate color="primary" class="mb-4" />
          <p>Signing you in…</p>
        </template>
      </v-card>
    </v-col>
  </v-row>
</template>
