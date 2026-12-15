<script setup>
/**
 * Where GitHub sign-in lands. allauth redirects here on success, and with
 * `?error=<code>` on failure.
 *
 * The session is checked first: if the person is signed in (for example a
 * stale GitHub link was replayed after an earlier sign-in worked), they go
 * straight on to where they were heading and no error is shown.
 */
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import AccountClosedNotice from '@/components/AccountClosedNotice.vue'
import { useSessionStore } from '@/stores/session'
import { ACCOUNT_CLOSED, githubErrorMessage, safeNext } from '@/utils/errors'

const session = useSessionStore()
const route = useRoute()
const router = useRouter()

/** @type {import('vue').Ref<'loading' | 'closed' | 'error'>} */
const state = ref('loading')
const message = ref('')

onMounted(async () => {
  await session.refresh()
  const next = safeNext(route.query.next)

  if (session.isAuthenticated) {
    await router.replace(next)
    return
  }
  if (session.pendingProviderSignup) {
    await router.replace({ name: 'provider-signup', query: { next } })
    return
  }
  if (route.query.error === ACCOUNT_CLOSED) {
    state.value = 'closed'
    return
  }
  message.value = githubErrorMessage(route.query.error)
  state.value = 'error'
})
</script>

<template>
  <v-row justify="center">
    <v-col cols="12" sm="8" md="6" lg="4">
      <v-card class="pa-4 text-center">
        <template v-if="state === 'loading'">
          <v-progress-circular indeterminate color="primary" class="mb-4" />
          <p>Signing you in…</p>
        </template>
        <template v-else>
          <AccountClosedNotice v-if="state === 'closed'" class="text-left" />
          <v-alert
            v-else
            type="error"
            variant="tonal"
            class="mb-4 text-left"
            role="alert"
            data-test="callback-error"
          >
            {{ message }}
          </v-alert>
          <v-btn color="primary" :to="{ name: 'login' }">Back to sign in</v-btn>
        </template>
      </v-card>
    </v-col>
  </v-row>
</template>
