<script setup>
/**
 * "Continue with GitHub". Renders only when the API has GitHub configured
 * (GITHUB_CLIENT_ID and GITHUB_CLIENT_SECRET set on the backend).
 */
import { computed, ref } from 'vue'

import { useSessionStore } from '@/stores/session'

const props = defineProps({
  /** App path to land on after signing in. */
  next: { type: String, default: '/' },
})

const session = useSessionStore()
const github = computed(() => session.providers.find((provider) => provider.id === 'github'))
const leaving = ref(false)

function start() {
  leaving.value = true
  session.loginWithProvider('github', props.next)
}
</script>

<template>
  <template v-if="github">
    <v-btn
      block
      size="large"
      color="#f0f6fc"
      prepend-icon="mdi-github"
      :loading="leaving"
      data-test="github-login"
      @click="start"
    >
      Continue with GitHub
    </v-btn>
    <div class="d-flex align-center my-5 text-medium-emphasis">
      <v-divider />
      <span class="mx-3 text-body-2 text-no-wrap">or use your email</span>
      <v-divider />
    </div>
  </template>
</template>
