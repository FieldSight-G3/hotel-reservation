<script setup>
import { computed, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import AccountClosedNotice from '@/components/AccountClosedNotice.vue'
import FormAlerts from '@/components/FormAlerts.vue'
import GitHubButton from '@/components/GitHubButton.vue'
import { useSessionStore } from '@/stores/session'
import { ACCOUNT_CLOSED, safeNext, toFormErrors } from '@/utils/errors'

const session = useSessionStore()
const route = useRoute()
const router = useRouter()

const next = computed(() => safeNext(route.query.next))
const form = reactive({ email: '', password: '' })
const errors = ref({ fields: {}, general: [], codes: [] })
const submitting = ref(false)
const accountClosed = computed(() => errors.value.codes.includes(ACCOUNT_CLOSED))

async function submit() {
  submitting.value = true
  errors.value = { fields: {}, general: [], codes: [] }
  try {
    await session.login({ email: form.email.trim(), password: form.password })
    if (session.isAuthenticated) await router.replace(next.value)
    else errors.value.general = ["Sign-in didn't finish. Please try again."]
  } catch (error) {
    errors.value = toFormErrors(error)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <v-row justify="center">
    <v-col cols="12" sm="8" md="6" lg="4">
      <v-card class="pa-2 pa-sm-4">
        <v-card-title as="h1" class="text-h5">Sign in</v-card-title>
        <v-card-text>
          <AccountClosedNotice v-if="accountClosed" />
          <FormAlerts v-else :messages="errors.general" />
          <GitHubButton :next="next" />
          <v-form @submit.prevent="submit">
            <v-text-field
              v-model="form.email"
              label="Email"
              type="email"
              autocomplete="email"
              required
              :error-messages="errors.fields.email"
            />
            <v-text-field
              v-model="form.password"
              label="Password"
              type="password"
              autocomplete="current-password"
              required
              :error-messages="errors.fields.password"
            />
            <v-btn type="submit" color="primary" block size="large" :loading="submitting">
              Sign in
            </v-btn>
          </v-form>
        </v-card-text>
        <v-card-actions class="justify-center">
          <span class="text-body-2">New here?</span>
          <v-btn variant="text" color="primary" :to="{ name: 'register', query: route.query }">
            Create an account
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-col>
  </v-row>
</template>
