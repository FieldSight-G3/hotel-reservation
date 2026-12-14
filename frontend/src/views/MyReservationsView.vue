<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import ReservationCard from '@/components/ReservationCard.vue'
import { useMyReservations } from '@/composables/useMyReservations'

const tabs = [
  { value: 'upcoming', label: 'Upcoming' },
  { value: 'past', label: 'Past' }
]

const route = useRoute()
const router = useRouter()
const activeTab = computed(() => (route.query.tab === 'past' ? 'past' : 'upcoming'))
const { data: reservations, isPending, isError } = useMyReservations(activeTab)

function selectTab(tab) {
  router.replace({ query: { ...route.query, tab } })
}
</script>

<template>
  <main class="my-reservations">
    <h1>My reservations</h1>
    <div class="tabs" role="tablist" aria-label="Reservations">
      <button
        v-for="tab in tabs"
        :key="tab.value"
        type="button"
        role="tab"
        :aria-selected="tab.value === activeTab"
        @click="selectTab(tab.value)"
      >
        {{ tab.label }}
      </button>
    </div>
    <p v-if="isPending">Loading your reservations…</p>
    <p v-else-if="isError" role="alert">We couldn't load your reservations. Please try again.</p>
    <p v-else-if="reservations.length === 0">You have no {{ activeTab }} reservations.</p>
    <ul v-else class="reservation-list">
      <li v-for="reservation in reservations" :key="reservation.id">
        <ReservationCard :reservation="reservation" />
      </li>
    </ul>
  </main>
</template>

<style scoped>
.my-reservations {
  max-width: 48rem;
  margin: 0 auto;
  padding: 1rem;
}
.tabs {
  display: flex;
  gap: 0.5rem;
  margin-bottom: 1rem;
}
.tabs button {
  padding: 0.5rem 1rem;
  border: 1px solid #d0d5dd;
  border-radius: 6px;
  background: white;
  cursor: pointer;
}
.tabs button[aria-selected='true'] {
  background: #1d2939;
  color: white;
}
.reservation-list {
  list-style: none;
  padding: 0;
  display: grid;
  gap: 0.75rem;
}
</style>
