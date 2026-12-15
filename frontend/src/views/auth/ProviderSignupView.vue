<script setup>
/**
 * Shown when GitHub did not share an email address (or it is already used
 * by another account). The user supplies one to finish signing in.
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import FormAlerts from '@/components/FormAlerts.vue'
import { useSessionStore } from '@/stores/session'
import { safeNext, toFormErrors } from '@/utils/errors'

const session = useSessionStore()
const route = useRoute()
const router = useRouter()

const form = reactive({ email: '' })
const errors = ref({ fields: {}, general: [] })
const submitting = ref(false)
const providerName = computed(() => session.pendingProviderSignup?.provider?.name ?? 'GitHub')

onMounted(() => {
  if (!session.pendingProviderSignup) router.replace({ name: 'login' })
})

async function submit() {
  submitting.value = true
  errors.value = { fields: {}, general: [] }
  try {
    await session.completeProviderSignup({ email: form.email.trim() })
    await router.replace(safeNext(route.query.next))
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
        <v-card-title as="h1" class="text-h5">Finish signing in</v-card-title>
        <v-card-text>
          <p class="mb-4">
            {{ providerName }} did not share an email address we can use. Enter the email for
            booking confirmations.
          </p>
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
            <v-btn type="submit" color="primary" block size="large" :loading="submitting">
              Continue
            </v-btn>
          </v-form>
        </v-card-text>
      </v-card>
    </v-col>
  </v-row>
</template>
