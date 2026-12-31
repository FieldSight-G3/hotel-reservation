<script setup>
/**
 * Check-in, check-out and guests, with the booking rules from `@/booking/stay`.
 * Used on the home page, the room page and as the booking page's first step.
 * Emits `submit` with `{checkIn, checkOut, guests}` only when the stay passes
 * every rule, and `update:edited` with whether the form differs from its props.
 */
import { computed, reactive, ref, watch } from 'vue'

import { MAX_GUESTS, earliestCheckOut, stayErrors } from '@/booking/stay'
import { hotelToday } from '@/utils/format'

const props = defineProps({
  /** Check-in to start with, `YYYY-MM-DD` or `''`. */
  checkIn: { type: String, default: '' },
  /** Check-out to start with, `YYYY-MM-DD` or `''`. */
  checkOut: { type: String, default: '' },
  /** Guests to start with. */
  guests: { type: Number, default: 1 },
  /** Show problems straight away, such as for a stay that came from a link. */
  showErrors: { type: Boolean, default: false },
  /** The submit button's text. */
  submitLabel: { type: String, default: 'See rooms' },
})

const emit = defineEmits(['submit', 'update:edited'])

const today = hotelToday()
const guestChoices = Array.from({ length: MAX_GUESTS }, (_, index) => index + 1)

const form = reactive({ checkIn: '', checkOut: '', guests: 1 })
watch(
  () => [props.checkIn, props.checkOut, props.guests],
  ([checkIn, checkOut, guests]) => Object.assign(form, { checkIn, checkOut, guests }),
  { immediate: true },
)

/** Compares values, so undoing an edit counts as not edited. */
const edited = computed(
  () =>
    form.checkIn !== props.checkIn ||
    form.checkOut !== props.checkOut ||
    Number(form.guests) !== props.guests,
)
// Immediate, so a parent hears `false` from a form that replaces an edited one.
watch(edited, (value) => emit('update:edited', value), { immediate: true })

const touched = ref(props.showErrors)
const errors = computed(() =>
  stayErrors({ ...form, guests: Number(form.guests), roomTypeId: null }, today),
)
const shownErrors = computed(() => (touched.value ? errors.value : {}))

function submit() {
  touched.value = true
  if (Object.keys(errors.value).length) return
  emit('submit', { checkIn: form.checkIn, checkOut: form.checkOut, guests: Number(form.guests) })
}
</script>

<template>
  <v-form novalidate data-test="stay-form" @submit.prevent="submit">
    <v-row dense>
      <v-col cols="12" sm="6" md="3">
        <v-text-field
          v-model="form.checkIn"
          label="Check-in"
          type="date"
          :min="today"
          :error-messages="shownErrors.check_in"
          data-test="check-in"
        />
      </v-col>
      <v-col cols="12" sm="6" md="3">
        <v-text-field
          v-model="form.checkOut"
          label="Check-out"
          type="date"
          :min="earliestCheckOut(form.checkIn, today)"
          :error-messages="shownErrors.check_out"
          data-test="check-out"
        />
      </v-col>
      <v-col cols="12" sm="6" md="3">
        <v-select
          v-model="form.guests"
          label="Guests"
          :items="guestChoices"
          :error-messages="shownErrors.guests"
          data-test="guests"
        />
      </v-col>
      <v-col cols="12" sm="6" md="3">
        <v-btn
          type="submit"
          color="primary"
          block
          height="50"
          class="mb-4 mb-sm-0"
          data-test="see-rooms"
        >
          {{ submitLabel }}
        </v-btn>
      </v-col>
    </v-row>
  </v-form>
</template>
