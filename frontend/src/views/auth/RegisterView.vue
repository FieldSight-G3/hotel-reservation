<script setup>
import { computed, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import FormAlerts from '@/components/FormAlerts.vue'
import GitHubButton from '@/components/GitHubButton.vue'
import { useSessionStore } from '@/stores/session'
import { safeNext, toFormErrors } from '@/utils/errors'

const session = useSessionStore()
const route = useRoute()
const router = useRouter()

const next = computed(() => safeNext(route.query.next, '/profile'))
const form = reactive({ email: '', password: '', confirm: '' })
const errors = ref({ fields: {}, general: [] })
const submitting = ref(false)

async function submit() {
  errors.value = { fields: {}, general: [] }
  if (form.password !== form.confirm) {
    errors.value.fields.confirm = ['The passwords do not match.']
    return
  }
  submitting.value = true
  try {
    await session.signup({ email: form.email.trim(), password: form.password })
    await router.replace(next.value)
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
        <v-card-title as="h1" class="text-h5">Create your account</v-card-title>
        <v-card-text>
          <GitHubButton :next="next" />
          <FormAlerts :messages="errors.general" />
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
              autocomplete="new-password"
              hint="At least 8 characters; not a common password."
              required
              :error-messages="errors.fields.password"
            />
            <v-text-field
              v-model="form.confirm"
              label="Confirm password"
              type="password"
              autocomplete="new-password"
              required
              :error-messages="errors.fields.confirm"
            />
            <v-btn type="submit" color="primary" block size="large" :loading="submitting">
              Create account
            </v-btn>
          </v-form>
        </v-card-text>
        <v-card-actions class="justify-center">
          <span class="text-body-2">Already have an account?</span>
          <v-btn variant="text" color="primary" :to="{ name: 'login', query: route.query }">
            Sign in
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-col>
  </v-row>
</template>
