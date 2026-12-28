/**
 * Loads Stripe.js once, for the payment form.
 *
 * Stripe.js comes from Stripe's own servers, as Stripe requires, and card details typed into its
 * Payment Element go straight to Stripe, never to our API.
 * @module payments/stripe
 */
import { loadStripe } from '@stripe/stripe-js'

let loading = null

/**
 * Stripe's publishable key (`pk_test_...`), from `VITE_STRIPE_PUBLISHABLE_KEY` in
 * `frontend/.env.local`. It must come from the same Stripe account as the API's secret key.
 * @returns {string} The key, or an empty string when it isn't set.
 */
export function publishableKey() {
  return import.meta.env.VITE_STRIPE_PUBLISHABLE_KEY || ''
}

/**
 * Load Stripe.js the first time it's needed and reuse it after that.
 * @returns {Promise<import('@stripe/stripe-js').Stripe | null>} Stripe, or `null` when no
 *   publishable key is set, so the page can say payment isn't available.
 */
export function getStripe() {
  if (!publishableKey()) return Promise.resolve(null)
  loading ??= loadStripe(publishableKey())
  return loading
}

/** Forget the loaded Stripe.js. For tests. */
export function resetStripe() {
  loading = null
}
