<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import PaymentForm from '@/components/payments/PaymentForm.vue'
import { useCancelReservation } from '@/composables/useCancelReservation'
import { modifyErrorMessage, useModifyReservation } from '@/composables/useModifyReservation'
import { differenceLabel, formatDate, formatMoney, formatTime, plural } from '@/utils/format'

const props = defineProps({
  reservation: { type: Object, required: true },
  option: { type: Object, required: true },
  stay: { type: Object, required: true },
})
const emit = defineEmits(['back'])

const change = useModifyReservation()
const keepCurrent = useCancelReservation()
const heading = ref(null)
const backButton = ref(null)
const keepButton = ref(null)
const statusMessage = ref(null)
const upgradePaid = ref(false)
const result = computed(() => change.data.value)
const upgradePending = computed(() => change.error.value?.body?.error?.code === 'upgrade_pending')
const difference = computed(() => Number(props.option.difference))
const noRefundInsideWindow = computed(
  () =>
    Number(props.option.new_total) < Number(props.reservation.total_price) &&
    difference.value === 0,
)
const confirmLabel = computed(() =>
  difference.value > 0 ? `Continue to pay ${formatMoney(difference.value)}` : 'Confirm change',
)

onMounted(() => heading.value.focus())

function focusAfterConfirm(pending) {
  if (pending) return
  if (change.isError.value) backButton.value.focus()
  else if (result.value) statusMessage.value.focus()
}

function focusAfterKeep(pending) {
  if (pending) return
  if (keepCurrent.isError.value) keepButton.value.focus()
  else if (keepCurrent.isSuccess.value) statusMessage.value.focus()
}

watch(change.isPending, focusAfterConfirm, { flush: 'post' })
watch(keepCurrent.isPending, focusAfterKeep, { flush: 'post' })

function confirmChange() {
  const newStay = { room_type_id: props.option.room_type_id, ...props.stay }
  change.mutate({ id: props.reservation.id, change: newStay })
}

function keepCurrentRoom() {
  keepCurrent.mutate(result.value.upgrade.id)
}
</script>

<template>
  <section class="confirm-change" aria-labelledby="confirm-title">
    <h2 id="confirm-title" ref="heading" tabindex="-1">Confirm your change</h2>
    <p>
      {{ option.room_type_name }}, {{ formatDate(stay.check_in) }} to
      {{ formatDate(stay.check_out) }},
      {{ plural(stay.guests, 'guest') }}
    </p>
    <template v-if="!result">
      <p class="total">New total {{ formatMoney(option.new_total) }}</p>
      <p class="difference">{{ differenceLabel(option.difference) }}</p>
      <p v-if="noRefundInsideWindow">
        It's past your full refund deadline, so the lower price isn't refunded.
      </p>
      <p v-if="change.isError.value" role="alert">{{ modifyErrorMessage(change.error.value) }}</p>
      <RouterLink v-if="upgradePending" to="/account/reservations"
        >Go to my reservations</RouterLink
      >
      <div class="actions">
        <button
          ref="backButton"
          type="button"
          :disabled="change.isPending.value"
          @click="emit('back')"
        >
          Back
        </button>
        <button
          type="button"
          class="primary"
          :disabled="change.isPending.value"
          @click="confirmChange"
        >
          {{ confirmLabel }}
        </button>
      </div>
    </template>
    <template v-else-if="result.result === 'changed'">
      <p ref="statusMessage" role="status" tabindex="-1">
        Your reservation has been changed.
        <template v-if="Number(result.refund) > 0">
          {{ formatMoney(result.refund) }} will be refunded to your card.
        </template>
      </p>
      <RouterLink to="/account/reservations">Back to my reservations</RouterLink>
    </template>
    <template v-else-if="keepCurrent.isSuccess.value">
      <p ref="statusMessage" role="status" tabindex="-1">Your current reservation is unchanged.</p>
      <RouterLink to="/account/reservations">Back to my reservations</RouterLink>
    </template>
    <template v-else>
      <p ref="statusMessage" role="status" tabindex="-1">
        Your new room is held until {{ formatTime(result.upgrade.hold_expires_at) }}. Pay
        {{ formatMoney(result.upgrade.amount_due) }} to finish the change. Until then, your current
        reservation stays as it is.
      </p>
      <template v-if="upgradePaid">
        <p role="status" data-test="upgrade-paid">
          Payment received. Your change is being confirmed.
        </p>
        <RouterLink to="/account/reservations">Back to my reservations</RouterLink>
      </template>
      <template v-else>
        <!-- Starting the payment again for the upgrade returns the payment the change created. -->
        <PaymentForm :reservation-id="result.upgrade.id" @paid="upgradePaid = true" />
        <p v-if="keepCurrent.isError.value" role="alert">
          We couldn't release the held room. Please try again.
        </p>
        <button
          ref="keepButton"
          type="button"
          :disabled="keepCurrent.isPending.value"
          @click="keepCurrentRoom"
        >
          Keep my current room
        </button>
      </template>
    </template>
  </section>
</template>

<style scoped>
.confirm-change {
  border: 1px solid #d0d5dd;
  border-radius: 8px;
  padding: 1rem;
}
.confirm-change h2 {
  margin-top: 0;
}
.total,
.difference {
  font-weight: 600;
}
.actions {
  display: flex;
  gap: 0.75rem;
}
.primary {
  font-weight: 600;
}
</style>
