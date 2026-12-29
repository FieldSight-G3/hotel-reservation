<script setup>
import { computed, ref } from 'vue'
import { RouterLink } from 'vue-router'

import CancelReservationDialog from '@/components/CancelReservationDialog.vue'
import { countNights, formatDate, formatMoney, plural } from '@/utils/format'

const statusLabels = {
  held: 'Awaiting payment',
  confirmed: 'Confirmed',
  cancelled: 'Cancelled',
  expired: 'Expired',
}

const props = defineProps({ reservation: { type: Object, required: true } })
const emit = defineEmits(['cancelled'])

const nights = computed(() => countNights(props.reservation.check_in, props.reservation.check_out))
const showCancelDialog = ref(false)
const cancelButton = ref(null)

function closeCancelDialog() {
  showCancelDialog.value = false
  cancelButton.value?.focus()
}

// The Cancel button goes away once the list reloads, so the page shows the result and takes focus.
function reportCancelled(result) {
  showCancelDialog.value = false
  emit('cancelled', { reservation: props.reservation, refund: result?.refund })
}
</script>

<template>
  <article class="reservation-card">
    <header>
      <h2>{{ reservation.room_type_name }}</h2>
      <span class="status" :class="`status-${reservation.status}`">{{
        statusLabels[reservation.status]
      }}</span>
    </header>
    <p class="dates">
      {{ formatDate(reservation.check_in) }} to {{ formatDate(reservation.check_out) }} ({{
        plural(nights, 'night')
      }})
    </p>
    <p>Room {{ reservation.room_number }}, {{ plural(reservation.num_guests, 'guest') }}</p>
    <p class="total">Total {{ formatMoney(reservation.total_price) }}</p>
    <RouterLink
      v-if="reservation.can_modify"
      class="change"
      :to="`/account/reservations/${reservation.id}/modify`"
    >
      Change reservation
    </RouterLink>
    <button
      v-if="reservation.can_cancel"
      ref="cancelButton"
      type="button"
      class="cancel"
      @click="showCancelDialog = true"
    >
      Cancel reservation
    </button>
    <CancelReservationDialog
      v-if="showCancelDialog"
      :reservation="reservation"
      @close="closeCancelDialog"
      @cancelled="reportCancelled"
    />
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
  background: rgb(var(--v-theme-surface-variant));
  color: rgb(var(--v-theme-on-surface-variant));
}
.status-confirmed {
  background: rgb(var(--v-theme-success));
  color: rgb(var(--v-theme-on-success));
}
.status-cancelled,
.status-expired {
  background: rgb(var(--v-theme-error));
  color: rgb(var(--v-theme-on-error));
}
.total {
  font-weight: 600;
}
.change {
  display: inline-block;
  margin-right: 0.5rem;
  padding: 0.4rem 0.9rem;
  border: 1px solid currentcolor;
  border-radius: 6px;
  color: inherit;
  text-decoration: none;
}
.cancel {
  padding: 0.4rem 0.9rem;
  border: 1px solid currentcolor;
  border-radius: 6px;
  color: rgb(var(--v-theme-error));
  cursor: pointer;
}
</style>
