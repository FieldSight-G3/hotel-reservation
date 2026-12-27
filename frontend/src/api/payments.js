/**
 * Payment API calls. The contract is in `docs/payments-api.md`.
 * @module api/payments
 */
import { apiFetch } from '@/api/client'

/**
 * Start paying for a held reservation or upgrade, or carry on with its payment. Calling it again
 * returns the same payment, so a retry or a second click can't charge twice. The server works out
 * the amount.
 * @param {number} reservationId The held reservation.
 * @returns {Promise<{payment_id: number, amount: string, status: string, failure_message: string,
 *   hold_expires_at: string, client_secret: string}>} What the payment form needs.
 */
export function startPayment(reservationId) {
  return apiFetch('/api/payments/intents/', {
    method: 'POST',
    body: JSON.stringify({ reservation_id: reservationId }),
  })
}
