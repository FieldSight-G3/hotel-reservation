<script setup>
import { computed, nextTick, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import ConfirmChange from '@/components/ConfirmChange.vue'
import RoomOption from '@/components/RoomOption.vue'
import { optionsErrorMessage, stayProblem, useModifyOptions } from '@/composables/useModifyOptions'
import { useMyReservation } from '@/composables/useMyReservations'
import { addDays, formatDate, hotelToday, plural } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const reservationId = computed(() => Number(route.params.id))
const { data: reservation, isPending, isError } = useMyReservation(reservationId)

const stay = computed(() => ({
  check_in: route.query.check_in ?? reservation.value?.check_in,
  check_out: route.query.check_out ?? reservation.value?.check_out,
  guests: Number(route.query.guests ?? reservation.value?.num_guests),
}))
const options = useModifyOptions(reservationId, stay)
const problem = computed(() => stayProblem(stay.value))
const chosen = ref(null)
const optionList = ref(null)
// The earliest dates use the hotel's today, as the server does, not the guest's own. The clock is
// read again when a date input gets focus, so a page left open past midnight stays right.
const now = ref(new Date())
const today = computed(() => hotelToday(now.value))
const earliestCheckOut = computed(() => addDays(stay.value.check_in || today.value, 1))

function isUnchanged(option) {
  const current = reservation.value
  return (
    option.room_type_id === current.room_type_id &&
    stay.value.check_in === current.check_in &&
    stay.value.check_out === current.check_out &&
    stay.value.guests === current.num_guests
  )
}

function choose(option) {
  chosen.value = { option, stay: { ...stay.value } }
}

async function backToOptions() {
  chosen.value = null
  await nextTick()
  optionList.value?.focus()
}

function readClock() {
  now.value = new Date()
}

function updateStay(field, value) {
  router.replace({ query: { ...route.query, [field]: value } })
}
</script>

<template>
  <section class="modify-reservation" aria-labelledby="modify-reservation-title">
    <nav aria-label="Breadcrumb" class="breadcrumb">
      <RouterLink to="/account/reservations">My reservations</RouterLink>
      <span aria-hidden="true">›</span>
      <span aria-current="page">Change reservation</span>
    </nav>
    <h1 id="modify-reservation-title">Change reservation</h1>
    <p v-if="isPending">Loading your reservation…</p>
    <p v-else-if="isError" role="alert">We couldn't load this reservation. Please try again.</p>
    <ConfirmChange
      v-else-if="chosen"
      :reservation="reservation"
      :option="chosen.option"
      :stay="chosen.stay"
      @back="backToOptions"
    />
    <template v-else>
      <p class="current-stay">
        Now: {{ reservation.room_type_name }}, {{ formatDate(reservation.check_in) }} to
        {{ formatDate(reservation.check_out) }}, {{ plural(reservation.num_guests, 'guest') }}
      </p>
      <form class="stay-form" @submit.prevent>
        <label>
          Check-in
          <input
            type="date"
            :min="today"
            :value="stay.check_in"
            @focus="readClock"
            @change="updateStay('check_in', $event.target.value)"
          />
        </label>
        <label>
          Check-out
          <input
            type="date"
            :min="earliestCheckOut"
            :value="stay.check_out"
            @focus="readClock"
            @change="updateStay('check_out', $event.target.value)"
          />
        </label>
        <label>
          Guests
          <input
            type="number"
            min="1"
            :value="stay.guests"
            @change="updateStay('guests', $event.target.value)"
          />
        </label>
      </form>
      <p v-if="problem" role="status">{{ problem }}</p>
      <p v-else-if="options.isLoading.value">Checking availability…</p>
      <p v-else-if="options.isError.value" role="alert">
        {{ optionsErrorMessage(options.error.value) }}
      </p>
      <ul v-else-if="options.data.value" ref="optionList" class="option-list" tabindex="-1">
        <li v-for="option in options.data.value" :key="option.room_type_id">
          <RoomOption
            :option="option"
            :is-current="option.room_type_id === reservation.room_type_id"
            :can-choose="!isUnchanged(option)"
            @choose="choose(option)"
          />
        </li>
      </ul>
    </template>
  </section>
</template>

<style scoped>
.modify-reservation {
  max-width: 48rem;
  margin: 0 auto;
  padding: 1rem;
}
.breadcrumb {
  display: flex;
  gap: 0.5rem;
  font-size: 0.9rem;
}
.stay-form {
  display: flex;
  flex-wrap: wrap;
  gap: 1rem;
  margin-bottom: 1rem;
}
.stay-form label {
  display: grid;
  gap: 0.25rem;
}
.option-list {
  list-style: none;
  padding: 0;
  display: grid;
  gap: 0.75rem;
}
</style>
