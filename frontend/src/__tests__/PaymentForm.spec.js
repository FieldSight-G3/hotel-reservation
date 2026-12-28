import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createVuetify } from 'vuetify'

import PaymentForm from '@/components/payments/PaymentForm.vue'
import { resetStripe } from '@/payments/stripe'
import { json, mockApi } from './helpers'

// A stand-in for Stripe.js, so no test loads Stripe's script or contacts Stripe.
const stripe = vi.hoisted(() => {
  const element = { mount: vi.fn(), destroy: vi.fn() }
  return {
    element,
    elements: vi.fn(() => ({ create: vi.fn(() => element) })),
    confirmPayment: vi.fn(),
  }
})
vi.mock('@stripe/stripe-js', () => ({ loadStripe: vi.fn(async () => stripe) }))

const URL = '/api/payments/intents/'
// Kept short and plain so the secret scan (Gitleaks) doesn't mistake it for a real one.
const CLIENT_SECRET = 'pi_fake'

function intent(overrides = {}) {
  return {
    payment_id: 12,
    amount: '300.00',
    status: 'requires_payment',
    failure_message: '',
    hold_expires_at: '2027-01-01T21:45:00Z',
    client_secret: CLIENT_SECRET,
    ...overrides,
  }
}

const SUCCEEDED = { paymentIntent: { status: 'succeeded' } }
const DECLINED = { error: { type: 'card_error', message: 'Your card was declined.' } }

let wrapper

async function mountForm() {
  wrapper = mount(PaymentForm, {
    props: { reservationId: 42 },
    global: { plugins: [createVuetify()] },
  })
  await flushPromises()
  return wrapper
}

async function clickPay() {
  await wrapper.get('[data-test="pay"]').trigger('click')
  await flushPromises()
}

describe('PaymentForm', () => {
  beforeEach(() => {
    vi.stubEnv('VITE_STRIPE_PUBLISHABLE_KEY', 'pk_test_placeholder')
    resetStripe()
    vi.clearAllMocks()
  })

  afterEach(() => {
    wrapper?.unmount()
    vi.unstubAllEnvs()
    vi.unstubAllGlobals()
  })

  it('shows the amount from the server and mounts Stripe’s payment fields', async () => {
    const api = mockApi({ [`POST ${URL}`]: () => json(200, intent()) })
    await mountForm()
    expect(JSON.parse(api.mock.calls[0][1].body)).toEqual({ reservation_id: 42 })
    expect(wrapper.get('[data-test="amount"]').text()).toBe('$300.00')
    expect(stripe.elements).toHaveBeenCalledWith({ clientSecret: CLIENT_SECRET })
    expect(stripe.element.mount).toHaveBeenCalledOnce()
  })

  it('disables Pay while a payment is confirming, so a double click pays once', async () => {
    mockApi({ [`POST ${URL}`]: () => json(200, intent()) })
    stripe.confirmPayment.mockReturnValue(new Promise(() => {}))
    await mountForm()
    const pay = wrapper.get('[data-test="pay"]')
    await pay.trigger('click')
    await pay.trigger('click')
    expect(stripe.confirmPayment).toHaveBeenCalledOnce()
    expect(pay.attributes('disabled')).toBeDefined()
  })

  it('shows why a card was declined and lets the guest retry the same payment', async () => {
    const api = mockApi({ [`POST ${URL}`]: () => json(200, intent()) })
    stripe.confirmPayment.mockResolvedValueOnce(DECLINED).mockResolvedValueOnce(SUCCEEDED)
    await mountForm()
    await clickPay()
    expect(wrapper.get('[role="alert"]').text()).toBe('Your card was declined.')
    expect(wrapper.emitted('paid')).toBeUndefined()

    await clickPay()
    expect(stripe.confirmPayment).toHaveBeenCalledTimes(2)
    expect(api).toHaveBeenCalledOnce()
    expect(wrapper.emitted('paid')).toHaveLength(1)
  })

  it('shows a general message for errors not written for guests', async () => {
    mockApi({ [`POST ${URL}`]: () => json(200, intent()) })
    stripe.confirmPayment.mockResolvedValue({
      error: { type: 'api_error', message: 'Internal detail' },
    })
    await mountForm()
    await clickPay()
    expect(wrapper.get('[role="alert"]').text()).toBe(
      "Your payment didn't go through. Please try again or use another card.",
    )
  })

  it('reports a successful payment', async () => {
    mockApi({ [`POST ${URL}`]: () => json(200, intent()) })
    stripe.confirmPayment.mockResolvedValue(SUCCEEDED)
    await mountForm()
    await clickPay()
    expect(stripe.confirmPayment).toHaveBeenCalledWith(
      expect.objectContaining({ redirect: 'if_required' }),
    )
    expect(wrapper.emitted('paid')).toHaveLength(1)
    expect(wrapper.find('[data-test="payment-paid"]').exists()).toBe(true)
  })

  it('shows why an earlier attempt failed', async () => {
    mockApi({
      [`POST ${URL}`]: () =>
        json(200, intent({ status: 'failed', failure_message: 'Your card has expired.' })),
    })
    await mountForm()
    expect(wrapper.get('[role="alert"]').text()).toBe('Your card has expired.')
    expect(wrapper.find('[data-test="pay"]').exists()).toBe(true)
  })

  it('says when the hold has ended, without a payment form', async () => {
    const message = 'Your hold has ended. Please check availability again.'
    mockApi({ [`POST ${URL}`]: () => json(409, { error: { code: 'hold_expired', message } }) })
    await mountForm()
    expect(wrapper.get('[role="alert"]').text()).toBe(message)
    expect(wrapper.find('[data-test="pay"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="retry-start"]').exists()).toBe(false)
  })

  it('offers to try again when Stripe is unreachable', async () => {
    const outage = {
      error: {
        code: 'payment_unavailable',
        message: "We couldn't reach the payment service. Please try again.",
      },
    }
    const replies = [json(502, outage), json(200, intent())]
    mockApi({ [`POST ${URL}`]: () => replies.shift() })
    await mountForm()
    expect(wrapper.get('[role="alert"]').text()).toBe(outage.error.message)
    await wrapper.get('[data-test="retry-start"]').trigger('click')
    await flushPromises()
    expect(wrapper.find('[data-test="pay"]').exists()).toBe(true)
  })

  it('treats a reservation that is already paid as paid', async () => {
    mockApi({
      [`POST ${URL}`]: () =>
        json(409, { error: { code: 'already_paid', message: 'Already paid.' } }),
    })
    await mountForm()
    expect(wrapper.emitted('paid')).toHaveLength(1)
  })

  it('says payment is unavailable when no Stripe key is set', async () => {
    vi.stubEnv('VITE_STRIPE_PUBLISHABLE_KEY', '')
    const api = mockApi({})
    await mountForm()
    expect(wrapper.find('[data-test="no-payments"]').exists()).toBe(true)
    expect(api).not.toHaveBeenCalled()
  })
})
