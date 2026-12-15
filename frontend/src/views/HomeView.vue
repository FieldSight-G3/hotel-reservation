<script setup>
import { useQuery } from '@tanstack/vue-query'

import { apiFetch } from '@/api/client'

const health = useQuery({
  queryKey: ['health'],
  queryFn: () => apiFetch('/api/health/'),
})
</script>

<template>
  <main>
    <h1>Willow</h1>
    <v-btn :to="{ name: 'booking' }" color="primary" size="large" class="my-4">Book a room</v-btn>
    <p v-if="health.isPending.value">Checking API…</p>
    <p v-else-if="health.isError.value">API unreachable</p>
    <p v-else>API status: {{ health.data.value.status }}</p>
  </main>
</template>
