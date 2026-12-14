<script setup>
import { cancelErrorMessage, useCancelReservation } from '@/composables/useCancelReservation'
import { formatDate, formatMoney } from '@/utils/format'

const props = defineProps({ reservation: { type: Object, required: true } })
const emit = defineEmits(['close'])

const cancellation = useCancelReservation()

function confirmCancel() {
  cancellation.mutate(props.reservation.id, { onSuccess: () => emit('close') })
}
</script>

<template>
  <div class="backdrop">
    <div class="dialog" role="dialog" aria-modal="true" aria-labelledby="cancel-title">
      <h2 id="cancel-title">Cancel this reservation?</h2>
      <p>
        {{ reservation.room_type_name }}, {{ formatDate(reservation.check_in) }} to
        {{ formatDate(reservation.check_out) }}
      </p>
      <p class="refund">Refund: {{ formatMoney(reservation.refund_if_cancelled) }}</p>
      <p v-if="cancellation.isError.value" role="alert">{{ cancelErrorMessage(cancellation.error.value) }}</p>
      <div class="actions">
        <button type="button" :disabled="cancellation.isPending.value" @click="emit('close')">Keep reservation</button>
        <button type="button" class="danger" :disabled="cancellation.isPending.value" @click="confirmCancel">
          {{ cancellation.isPending.value ? 'Cancelling…' : 'Cancel reservation' }}
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.backdrop {
  position: fixed;
  inset: 0;
  display: grid;
  place-items: center;
  padding: 1rem;
  background: rgb(0 0 0 / 40%);
}
.dialog {
  width: min(28rem, 100%);
  padding: 1.25rem;
  border-radius: 8px;
  background: white;
}
.dialog h2 {
  margin-top: 0;
}
.refund {
  font-weight: 600;
}
.actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 0.5rem;
}
.actions button {
  padding: 0.5rem 1rem;
  border: 1px solid #d0d5dd;
  border-radius: 6px;
  background: white;
  cursor: pointer;
}
.actions .danger {
  border-color: #d92d20;
  background: #d92d20;
  color: white;
}
</style>
