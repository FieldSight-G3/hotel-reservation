<script setup>
/**
 * Shows general (non-field) form errors as one alert.
 */
defineProps({
  /** Messages to show; nothing renders when empty. */
  messages: { type: Array, default: () => [] },
})
</script>

<template>
  <v-alert v-if="messages.length" type="error" variant="tonal" class="mb-4" role="alert">
    <div v-for="message in messages" :key="message">{{ message }}</div>
  </v-alert>
</template>
