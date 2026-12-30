<script setup>
import { computed, nextTick, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import ReservationCard from '@/components/ReservationCard.vue'
import { useMyReservations } from '@/composables/useMyReservations'
import { formatDate, formatMoney } from '@/utils/format'

const tabs = [
  { value: 'upcoming', label: 'Upcoming' },
  { value: 'past', label: 'Past' },
]

const route = useRoute()
const router = useRouter()
const activeTab = computed(() => (route.query.tab === 'past' ? 'past' : 'upcoming'))
const { data: reservations, isPending, isError } = useMyReservations(activeTab)
const cancelled = ref(null)
const cancelledMessage = ref(null)

function selectTab(tab) {
  cancelled.value = null
  router.replace({ query: { ...route.query, tab } })
}

async function showCancelled(cancellation) {
  cancelled.value = cancellation
  await nextTick()
  cancelledMessage.value.focus()
}
</script>

<template>
  <section class="my-reservations" aria-labelledby="my-reservations-title">
    <h1 id="my-reservations-title">My reservations</h1>
    <div class="tabs" role="group" aria-label="Show reservations">
      <button
        v-for="tab in tabs"
        :key="tab.value"
        type="button"
        :aria-pressed="tab.value === activeTab"
        @click="selectTab(tab.value)"
      >
        {{ tab.label }}
      </button>
    </div>
    <p v-if="cancelled" ref="cancelledMessage" class="cancelled" role="status" tabindex="-1">
      Your {{ cancelled.reservation.room_type_name }} reservation for
      {{ formatDate(cancelled.reservation.check_in) }} to
      {{ formatDate(cancelled.reservation.check_out) }} has been cancelled.
      <template v-if="Number(cancelled.refund) > 0">
        {{ formatMoney(cancelled.refund) }} will be refunded to your card.
      </template>
      <template v-else>There's nothing to refund.</template>
    </p>
    <p v-if="isPending">Loading your reservations…</p>
    <p v-else-if="isError" role="alert">We couldn't load your reservations. Please try again.</p>
    <p v-else-if="reservations.length === 0">You have no {{ activeTab }} reservations.</p>
    <ul v-else class="reservation-list">
      <li v-for="reservation in reservations" :key="reservation.id">
        <ReservationCard :reservation="reservation" @cancelled="showCancelled" />
      </li>
    </ul>
  </section>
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
  cursor: pointer;
}
.tabs button[aria-pressed='true'] {
  background: rgb(var(--v-theme-primary));
  color: rgb(var(--v-theme-on-primary));
}
.cancelled {
  padding: 0.75rem 1rem;
  border-radius: 6px;
  background: rgb(var(--v-theme-success));
  color: rgb(var(--v-theme-on-success));
}
.reservation-list {
  list-style: none;
  padding: 0;
  display: grid;
  gap: 0.75rem;
}
</style>
