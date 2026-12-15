<script setup>
/**
 * Shown when someone signs in to an account that has been closed.
 * Closed accounts stay closed; the hotel reopens them on request.
 */
import { SUPPORT_EMAIL } from '@/config'

const mailto = `mailto:${SUPPORT_EMAIL}?subject=${encodeURIComponent('Please reopen my Willow account')}`
</script>

<template>
  <v-alert
    type="warning"
    variant="tonal"
    class="mb-4"
    role="alert"
    title="This account has been closed"
    data-test="account-closed"
  >
    To reopen it, email
    <a :href="mailto" class="text-primary font-weight-medium">{{ SUPPORT_EMAIL }}</a>
    from the address you signed up with, and we'll get you back in.
  </v-alert>
</template>
