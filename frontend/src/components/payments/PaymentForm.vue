<script setup>
/**
 * Pays for a held reservation or upgrade with Stripe's Payment Element (#14).
 *
 * The server sets the amount and creates one payment per reservation, so a retry after a declined
 * card, a second click or a reload carries on with the same payment instead of charging twice.
 * Card details are typed into Stripe's own fields and go straight to Stripe.
 *
 * Emits `paid` once Stripe accepts the payment. The booking is confirmed a moment later, when
 * Stripe's webhook reaches the API, so the page should reload the reservation to see it.
 */
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'

import FormAlerts from '@/components/FormAlerts.vue'
import { startPayment } from '@/api/payments'
import { getStripe } from '@/payments/stripe'
import { toFormErrors } from '@/utils/errors'
import { formatMoney } from '@/utils/format'

const props = defineProps({
  /** The held reservation, or held upgrade, to pay for. */
  reservationId: { type: Number, required: true },
})
const emit = defineEmits(['paid'])

/** Stripe writes these errors for customers to read; anything else gets the general message. */
const GUEST_ERROR_TYPES = new Set(['card_error', 'validation_error'])
const GENERAL_FAILURE = "Your payment didn't go through. Please try again or use another card."

/** `loading`, `ready`, `paid`, `unavailable` (no Stripe key), `ended` (hold over) or `error`. */
const state = ref('loading')
const payment = ref(null)
const messages = ref([])
const confirming = ref(false)
const mountPoint = ref(null)
let stripe = null
let elements = null
let paymentElement = null

async function start() {
  state.value = 'loading'
  messages.value = []
  try {
    stripe = await getStripe()
  } catch {
    messages.value = ["We couldn't load the payment form. Check your connection and try again."]
    state.value = 'error'
    return
  }
  if (!stripe) {
    state.value = 'unavailable'
    return
  }
  try {
    payment.value = await startPayment(props.reservationId)
  } catch (error) {
    const errors = toFormErrors(error)
    if (errors.codes.includes('already_paid')) {
      state.value = 'paid'
      emit('paid')
      return
    }
    messages.value = errors.general
    const ended = ['hold_expired', 'nothing_to_pay'].some((code) => errors.codes.includes(code))
    state.value = ended ? 'ended' : 'error'
    return
  }
  if (payment.value.status === 'failed' && payment.value.failure_message) {
    messages.value = [payment.value.failure_message]
  }
  state.value = 'ready'
  await nextTick()
  elements = stripe.elements({ clientSecret: payment.value.client_secret })
  paymentElement = elements.create('payment')
  paymentElement.mount(mountPoint.value)
}

async function pay() {
  if (confirming.value) return
  confirming.value = true
  messages.value = []
  try {
    const { error, paymentIntent } = await stripe.confirmPayment({
      elements,
      // Redirects are off for our Payment Intents, so the guest stays on this page.
      redirect: 'if_required',
      confirmParams: { return_url: window.location.href },
    })
    if (error) {
      const safe = GUEST_ERROR_TYPES.has(error.type) && error.message
      messages.value = [safe ? error.message : GENERAL_FAILURE]
    } else if (['succeeded', 'processing'].includes(paymentIntent?.status)) {
      state.value = 'paid'
      emit('paid')
    } else {
      messages.value = [GENERAL_FAILURE]
    }
  } catch {
    messages.value = [GENERAL_FAILURE]
  } finally {
    confirming.value = false
  }
}

onMounted(start)
onBeforeUnmount(() => paymentElement?.destroy())
</script>

<template>
  <div data-test="payment-form">
    <v-skeleton-loader v-if="state === 'loading'" type="paragraph" data-test="payment-loading" />

    <v-alert
      v-else-if="state === 'unavailable'"
      type="info"
      variant="tonal"
      data-test="no-payments"
    >
      Online payment isn't available yet.
    </v-alert>

    <v-alert v-else-if="state === 'paid'" type="success" variant="tonal" data-test="payment-paid">
      Payment received.
    </v-alert>

    <FormAlerts v-else-if="state === 'ended'" :messages="messages" />

    <template v-else-if="state === 'error'">
      <FormAlerts :messages="messages" />
      <v-btn variant="tonal" data-test="retry-start" @click="start">Try again</v-btn>
    </template>

    <template v-else>
      <p class="text-subtitle-1 mb-3">
        Amount due <strong data-test="amount">{{ formatMoney(payment.amount) }}</strong>
      </p>
      <div ref="mountPoint" class="mb-4" data-test="payment-element" />
      <FormAlerts :messages="messages" />
      <v-btn
        color="primary"
        size="large"
        block
        :loading="confirming"
        :disabled="confirming"
        data-test="pay"
        @click="pay"
      >
        Pay {{ formatMoney(payment.amount) }}
      </v-btn>
      <p class="text-caption text-medium-emphasis mt-2">
        Card details go straight to Stripe. We never see or store them.
      </p>
    </template>
  </div>
</template>
