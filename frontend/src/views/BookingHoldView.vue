<script setup>
/**
 * A guest's hold: what's held, how long is left, and paying for it (#14).
 *
 * After payment the booking is confirmed by Stripe's webhook, not by this page, so the page
 * reloads the hold until it shows as confirmed.
 */
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import FormAlerts from '@/components/FormAlerts.vue'
import PaymentForm from '@/components/payments/PaymentForm.vue'
import { draftQuery } from '@/booking/stay'
import { useHold, useReleaseHold } from '@/composables/useBooking'
import { toFormErrors } from '@/utils/errors'
import { countNights, formatDate, formatMoney, formatTime, plural } from '@/utils/format'

/** How long to wait for the webhook before saying the booking will show as confirmed soon. */
const CONFIRM_WAIT_MS = 30_000

const route = useRoute()
const router = useRouter()

const paid = ref(false)
const waitedLong = ref(false)
const hold = useHold(() => route.params.id, paid)
const reservation = computed(() => hold.data.value)

const now = ref(Date.now())
let timer
let waitTimer
onMounted(() => {
  timer = setInterval(() => (now.value = Date.now()), 1000)
})
onBeforeUnmount(() => {
  clearInterval(timer)
  clearTimeout(waitTimer)
})

function onPaid() {
  paid.value = true
  waitTimer = setTimeout(() => (waitedLong.value = true), CONFIRM_WAIT_MS)
  hold.refetch()
}

const remainingMs = computed(() =>
  reservation.value?.hold_expires_at
    ? new Date(reservation.value.hold_expires_at).getTime() - now.value
    : 0,
)
const state = computed(() => {
  const status = reservation.value?.status
  // Paid but not confirmed yet: the webhook is on its way, even if the hold time just ran out.
  if (status === 'held' && paid.value) return 'confirming'
  if (status === 'held') return remainingMs.value > 0 ? 'held' : 'expired'
  return status
})
const countdown = computed(() => {
  const seconds = Math.max(0, Math.ceil(remainingMs.value / 1000))
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`
})
const nights = computed(() =>
  reservation.value ? countNights(reservation.value.check_in, reservation.value.check_out) : 0,
)
const loadErrors = computed(() => {
  if (!hold.isError.value) return []
  if (hold.error.value?.status === 404) return ["We couldn't find that hold."]
  return toFormErrors(hold.error.value).general
})

/** Back to the room step with the same stay, to pick again. */
function bookAgain() {
  const { check_in: checkIn, check_out: checkOut, num_guests: guests } = reservation.value
  return router.push({
    name: 'booking',
    query: draftQuery({ checkIn, checkOut, guests, roomTypeId: null }, 'room'),
  })
}

const release = useReleaseHold()
const releaseErrors = ref([])
function releaseHold() {
  releaseErrors.value = []
  release.mutate(reservation.value.id, {
    onSuccess: bookAgain,
    onError: (error) => (releaseErrors.value = toFormErrors(error).general),
  })
}
</script>

<template>
  <v-row justify="center">
    <v-col cols="12" md="8" lg="6">
      <h1 class="text-h4 mb-4">Your hold</h1>

      <v-skeleton-loader v-if="hold.isPending.value" type="article, actions" />

      <!-- A hold just created is already cached; keep showing it if a reload fails. -->
      <template v-else-if="hold.isError.value && !reservation">
        <FormAlerts :messages="loadErrors" />
        <v-btn :to="{ name: 'booking' }" color="primary">Book a room</v-btn>
      </template>

      <v-card v-else data-test="hold">
        <v-alert
          v-if="state === 'held'"
          type="success"
          variant="tonal"
          rounded="0"
          data-test="hold-active"
        >
          Your room is held until {{ formatTime(reservation.hold_expires_at) }}.
          <strong role="timer" aria-live="off" data-test="countdown">{{ countdown }}</strong>
          left to pay.
        </v-alert>
        <v-alert
          v-else-if="state === 'expired'"
          type="warning"
          variant="tonal"
          rounded="0"
          data-test="hold-expired"
        >
          Your hold ended, so the room was released. Check again to see what's still free.
        </v-alert>
        <v-alert
          v-else-if="state === 'confirming'"
          type="info"
          variant="tonal"
          rounded="0"
          role="status"
          data-test="hold-confirming"
        >
          <template v-if="waitedLong">
            Your payment went through. Your booking will show as confirmed shortly.
          </template>
          <template v-else>Payment received. Confirming your booking…</template>
        </v-alert>
        <v-alert
          v-else-if="state === 'confirmed'"
          type="success"
          variant="tonal"
          rounded="0"
          data-test="hold-confirmed"
        >
          This stay is booked.
        </v-alert>
        <v-alert v-else type="info" variant="tonal" rounded="0" data-test="hold-released">
          This hold was released.
        </v-alert>

        <v-card-item>
          <v-card-title tag="h2" class="text-h6">{{ reservation.room_type_name }}</v-card-title>
        </v-card-item>
        <v-card-text>
          <v-table density="compact" class="bg-transparent">
            <tbody>
              <tr>
                <th scope="row">Check-in</th>
                <td>{{ formatDate(reservation.check_in) }}</td>
              </tr>
              <tr>
                <th scope="row">Check-out</th>
                <td>{{ formatDate(reservation.check_out) }} ({{ plural(nights, 'night') }})</td>
              </tr>
              <tr>
                <th scope="row">Guests</th>
                <td>{{ reservation.num_guests }}</td>
              </tr>
              <tr>
                <th scope="row">Total</th>
                <td class="text-h6">{{ formatMoney(reservation.total_price) }}</td>
              </tr>
            </tbody>
          </v-table>
          <FormAlerts :messages="releaseErrors" />
          <PaymentForm
            v-if="state === 'held'"
            class="mt-4"
            :reservation-id="reservation.id"
            @paid="onPaid"
          />
        </v-card-text>

        <v-card-actions class="flex-wrap ga-2 pa-4">
          <v-btn
            v-if="state === 'held'"
            variant="text"
            :loading="release.isPending.value"
            data-test="release-hold"
            @click="releaseHold"
          >
            Release this hold
          </v-btn>
          <v-btn
            v-else-if="!['confirmed', 'confirming'].includes(state)"
            color="primary"
            data-test="book-again"
            @click="bookAgain"
          >
            Check availability again
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-col>
  </v-row>
</template>
