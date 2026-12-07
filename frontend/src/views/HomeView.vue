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
    <h1>Hotel Reservation System</h1>
    <p v-if="health.isPending.value">Checking API…</p>
    <p v-else-if="health.isError.value">API unreachable</p>
    <p v-else>API status: {{ health.data.value.status }}</p>
  </main>
</template>
