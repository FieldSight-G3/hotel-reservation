import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'

import ReservationCard from '@/components/ReservationCard.vue'

const cancellableStay = {
  id: 7,
  room_type_name: 'Deluxe King',
  room_number: '204',
  check_in: '2027-01-05',
  check_out: '2027-01-08',
  num_guests: 2,
  total_price: '540.00',
  status: 'confirmed',
  can_cancel: true,
  refund_if_cancelled: '540.00',
}

function mountCard(reservation, options = {}) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const global = { plugins: [[VueQueryPlugin, { queryClient }]] }
  return mount(ReservationCard, { props: { reservation }, global, ...options })
}

async function openDialog(wrapper) {
  await wrapper.get('button.cancel').trigger('click')
  return wrapper.get('[role="dialog"]')
}

describe('Cancel reservation', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('shows the refund, cancels on confirm, closes the dialog and reports the refund', async () => {
    const cancelled = new Response(JSON.stringify({ status: 'cancelled', refund: '540.00' }))
    const fetchMock = vi.fn().mockResolvedValue(cancelled)
    vi.stubGlobal('fetch', fetchMock)
    const wrapper = mountCard(cancellableStay)
    const dialog = await openDialog(wrapper)
    expect(dialog.text()).toContain('Refund: $540.00')
    await dialog.get('button.danger').trigger('click')
    await flushPromises()
    expect(fetchMock.mock.calls[0][0]).toBe('/api/reservations/7/cancel/')
    expect(fetchMock.mock.calls[0][1].method).toBe('POST')
    expect(wrapper.find('[role="dialog"]').exists()).toBe(false)
    const report = { reservation: cancellableStay, refund: '540.00' }
    expect(wrapper.emitted('cancelled')).toEqual([[report]])
  })

  it('explains when the reservation can no longer be cancelled and refocuses Keep reservation', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('', { status: 409 })))
    const wrapper = mountCard(cancellableStay, { attachTo: document.body })
    const dialog = await openDialog(wrapper)
    const [keepButton, confirmButton] = dialog.findAll('button')
    confirmButton.element.focus()
    await confirmButton.trigger('click')
    await flushPromises()
    expect(wrapper.get('[role="alert"]').text()).toBe(
      'This reservation can no longer be cancelled.',
    )
    expect(document.activeElement).toBe(keepButton.element)
    wrapper.unmount()
  })

  it('moves focus into the dialog, keeps Tab inside it and returns focus on Escape', async () => {
    const wrapper = mountCard(cancellableStay, { attachTo: document.body })
    const dialog = await openDialog(wrapper)
    const [keepButton, confirmButton] = dialog.findAll('button')
    expect(document.activeElement).toBe(keepButton.element)
    await dialog.trigger('keydown', { key: 'Tab' })
    expect(document.activeElement).toBe(confirmButton.element)
    await dialog.trigger('keydown', { key: 'Escape' })
    expect(wrapper.find('[role="dialog"]').exists()).toBe(false)
    expect(document.activeElement).toBe(wrapper.get('button.cancel').element)
    wrapper.unmount()
  })

  it('hides the cancel button when the policy no longer allows it', () => {
    const wrapper = mountCard({ ...cancellableStay, can_cancel: false })
    expect(wrapper.find('button.cancel').exists()).toBe(false)
  })
})
