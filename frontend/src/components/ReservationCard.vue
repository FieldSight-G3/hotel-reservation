<script setup>
import { computed } from 'vue'

import { countNights, formatDate, formatMoney, plural } from '@/utils/format'

const statusLabels = {
  held: 'Awaiting payment',
  confirmed: 'Confirmed',
  cancelled: 'Cancelled',
  expired: 'Expired'
}

const props = defineProps({ reservation: { type: Object, required: true } })

const nights = computed(() => countNights(props.reservation.check_in, props.reservation.check_out))
</script>

<template>
  <article class="reservation-card">
    <header>
      <h2>{{ reservation.room_type_name }}</h2>
      <span class="status" :class="`status-${reservation.status}`">{{ statusLabels[reservation.status] }}</span>
    </header>
    <p class="dates">
      {{ formatDate(reservation.check_in) }} to {{ formatDate(reservation.check_out) }} ({{ plural(nights, 'night') }})
    </p>
    <p>Room {{ reservation.room_number }}, {{ plural(reservation.num_guests, 'guest') }}</p>
    <p class="total">Total {{ formatMoney(reservation.total_price) }}</p>
  </article>
</template>

<style scoped>
.reservation-card {
  border: 1px solid #d0d5dd;
  border-radius: 8px;
  padding: 1rem;
}
.reservation-card header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 1rem;
}
.reservation-card h2 {
  margin: 0;
  font-size: 1.1rem;
}
.status {
  font-size: 0.85rem;
  padding: 0.15rem 0.5rem;
  border-radius: 999px;
  background: #eef2f6;
}
.status-confirmed {
  background: #dcfae6;
}
.status-cancelled,
.status-expired {
  background: #fee4e2;
}
.total {
  font-weight: 600;
}
</style>
