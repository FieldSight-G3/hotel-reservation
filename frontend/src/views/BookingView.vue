<script setup>
/**
 * Book a room in three steps: the stay, a room type, then review and hold.
 *
 * Every choice is kept in the URL query (see `@/booking/stay`), so the first
 * two steps work signed out, and a guest who signs in at the last step comes
 * back to it with nothing lost. Holding the room needs an account.
 */
import { computed, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import FormAlerts from '@/components/FormAlerts.vue'
import RoomTypeOption from '@/components/RoomTypeOption.vue'
import {
  MAX_GUESTS,
  currentStep,
  draftQuery,
  earliestCheckOut,
  readDraft,
  stayErrors,
} from '@/booking/stay'
import { useAvailability, useCreateHold } from '@/composables/useBooking'
import { useSessionStore } from '@/stores/session'
import { toFormErrors } from '@/utils/errors'
import { countNights, formatDate, formatMoney, hotelToday, plural } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const session = useSessionStore()

const today = hotelToday()
const draft = computed(() => readDraft(route.query))
const step = computed(() => currentStep(route.query.step, draft.value, today))
const nights = computed(() =>
  draft.value.checkIn && draft.value.checkOut
    ? countNights(draft.value.checkIn, draft.value.checkOut)
    : 0,
)

const steps = [
  { value: 'stay', title: 'Your stay' },
  { value: 'room', title: 'Choose a room' },
  { value: 'review', title: 'Review and hold' },
]
const stepIndex = computed(() => steps.findIndex((item) => item.value === step.value))
const guestChoices = Array.from({ length: MAX_GUESTS }, (_, index) => index + 1)

/** A message carried back to an earlier step, such as "that room was just taken". */
const notice = ref('')

function goTo(nextStep, changes = {}) {
  return router.push({
    name: 'booking',
    query: draftQuery({ ...draft.value, ...changes }, nextStep),
  })
}

// Step 1: the stay.
const form = reactive({ checkIn: '', checkOut: '', guests: 1 })
const showStayErrors = ref(Boolean(route.query.check_in || route.query.check_out))
const formErrors = computed(() =>
  showStayErrors.value ? stayErrors({ ...form, roomTypeId: null }, today) : {},
)

watch(
  draft,
  (value) =>
    Object.assign(form, { checkIn: value.checkIn, checkOut: value.checkOut, guests: value.guests }),
  { immediate: true },
)

function submitStay() {
  showStayErrors.value = true
  if (Object.keys(stayErrors({ ...form, roomTypeId: null }, today)).length) return
  notice.value = ''
  goTo('room', { checkIn: form.checkIn, checkOut: form.checkOut, guests: Number(form.guests) })
}

// Step 2: the room type.
const availability = useAvailability(draft, () => step.value !== 'stay')
const options = computed(() => availability.data.value ?? [])
const anyAvailable = computed(() => options.value.some((option) => option.available))
const availabilityErrors = computed(() =>
  availability.isError.value ? toFormErrors(availability.error.value).general : [],
)

function chooseRoom(option) {
  notice.value = ''
  goTo('review', { roomTypeId: option.room_type_id })
}

// Step 3: review and hold.
const chosen = computed(() =>
  options.value.find((option) => option.room_type_id === draft.value.roomTypeId),
)
const hold = useCreateHold()
const holdErrors = ref([])

function signInAndComeBack() {
  return router.push({ name: 'login', query: { next: route.fullPath } })
}

function holdFailed(error) {
  const { general, codes } = toFormErrors(error)
  // Any signed-in guest may hold a room, so a 403 here means the session or its
  // CSRF token went stale (DRF's default for an ended session), not a missing role.
  if (error?.status === 401 || error?.status === 403 || codes.includes('not_authenticated')) {
    session.setUser(null)
    signInAndComeBack()
  } else if (codes.includes('room_unavailable') || codes.includes('capacity_exceeded')) {
    notice.value = general[0]
    goTo('room')
  } else {
    holdErrors.value = general
  }
}

function reserve() {
  holdErrors.value = []
  if (!session.isAuthenticated) {
    signInAndComeBack()
    return
  }
  const { roomTypeId, checkIn, checkOut, guests } = draft.value
  hold.mutate(
    { roomTypeId, checkIn, checkOut, guests },
    {
      onSuccess: (created) =>
        router.push({ name: 'booking-hold', params: { id: String(created.id) } }),
      onError: holdFailed,
    },
  )
}
</script>

<template>
  <div class="booking mx-auto">
    <h1 class="text-h4 mb-4">Book a room</h1>

    <v-stepper :model-value="stepIndex" flat bg-color="transparent" class="mb-4">
      <v-stepper-header>
        <template v-for="(item, index) in steps" :key="item.value">
          <v-divider v-if="index" />
          <v-stepper-item
            :value="index"
            :title="item.title"
            :complete="index < stepIndex"
            :aria-current="index === stepIndex ? 'step' : undefined"
            color="primary"
          />
        </template>
      </v-stepper-header>
    </v-stepper>

    <!-- Step 1 -->
    <v-card v-if="step === 'stay'" data-test="step-stay">
      <v-card-title as="h2" class="text-h6">When are you staying?</v-card-title>
      <v-card-text>
        <v-form novalidate @submit.prevent="submitStay">
          <v-row>
            <v-col cols="12" sm="4">
              <v-text-field
                v-model="form.checkIn"
                label="Check-in"
                type="date"
                :min="today"
                :error-messages="formErrors.check_in"
                data-test="check-in"
              />
            </v-col>
            <v-col cols="12" sm="4">
              <v-text-field
                v-model="form.checkOut"
                label="Check-out"
                type="date"
                :min="earliestCheckOut(form.checkIn, today)"
                :error-messages="formErrors.check_out"
                data-test="check-out"
              />
            </v-col>
            <v-col cols="12" sm="4">
              <v-select
                v-model="form.guests"
                label="Guests"
                :items="guestChoices"
                :error-messages="formErrors.guests"
                data-test="guests"
              />
            </v-col>
          </v-row>
          <div class="d-flex justify-end">
            <v-btn type="submit" color="primary" size="large" data-test="see-rooms">
              See rooms
            </v-btn>
          </div>
        </v-form>
      </v-card-text>
    </v-card>

    <!-- Steps 2 and 3 share the stay summary. -->
    <template v-else>
      <v-sheet
        class="d-flex flex-wrap align-center ga-2 pa-3 mb-4 rounded"
        color="surface-variant"
        data-test="stay-summary"
      >
        <v-icon icon="mdi-calendar-range" />
        <span>
          {{ formatDate(draft.checkIn) }} – {{ formatDate(draft.checkOut) }} ·
          {{ plural(nights, 'night') }} · {{ plural(draft.guests, 'guest') }}
        </span>
        <v-spacer />
        <v-btn variant="text" size="small" data-test="change-stay" @click="goTo('stay')">
          Change
        </v-btn>
      </v-sheet>

      <!-- Step 2 -->
      <section v-if="step === 'room'" data-test="step-room" aria-labelledby="room-heading">
        <h2 id="room-heading" class="text-h6 mb-3">Choose a room</h2>
        <v-alert
          v-if="notice"
          type="warning"
          variant="tonal"
          class="mb-4"
          role="alert"
          data-test="notice"
        >
          {{ notice }}
        </v-alert>

        <v-row v-if="availability.isPending.value">
          <v-col v-for="n in 3" :key="n" cols="12" md="4">
            <v-skeleton-loader type="article, actions" />
          </v-col>
        </v-row>

        <template v-else-if="availability.isError.value">
          <FormAlerts :messages="availabilityErrors" />
          <v-btn variant="outlined" @click="availability.refetch()">Try again</v-btn>
        </template>

        <template v-else>
          <v-alert
            v-if="!anyAvailable"
            type="info"
            variant="tonal"
            class="mb-4"
            data-test="no-rooms"
          >
            Nothing is free for these dates and guests. Try other dates or fewer guests.
            <template #append>
              <v-btn variant="text" @click="goTo('stay')">Change stay</v-btn>
            </template>
          </v-alert>
          <v-row>
            <v-col v-for="option in options" :key="option.room_type_id" cols="12" sm="6" lg="4">
              <RoomTypeOption
                :option="option"
                :nights="nights"
                :guests="draft.guests"
                :selected="option.room_type_id === draft.roomTypeId"
                @choose="chooseRoom"
              />
            </v-col>
          </v-row>
        </template>
      </section>

      <!-- Step 3 -->
      <section v-else data-test="step-review" aria-labelledby="review-heading">
        <h2 id="review-heading" class="text-h6 mb-3">Review and hold</h2>

        <v-skeleton-loader v-if="availability.isPending.value" type="article, actions" />

        <template v-else-if="availability.isError.value">
          <FormAlerts :messages="availabilityErrors" />
          <v-btn variant="outlined" @click="availability.refetch()">Try again</v-btn>
        </template>

        <v-alert
          v-else-if="!chosen?.available"
          type="warning"
          variant="tonal"
          data-test="choice-gone"
        >
          That room type isn't available for these dates any more.
          <template #append>
            <v-btn variant="text" @click="goTo('room')">Choose another</v-btn>
          </template>
        </v-alert>

        <v-card v-else>
          <v-card-item>
            <v-card-title tag="h3" class="text-h6">{{ chosen.room_type_name }}</v-card-title>
            <v-card-subtitle>Sleeps up to {{ chosen.max_guests }}</v-card-subtitle>
          </v-card-item>
          <v-card-text>
            <v-table density="compact" class="bg-transparent mb-2">
              <tbody>
                <tr>
                  <th scope="row">Check-in</th>
                  <td>{{ formatDate(draft.checkIn) }}</td>
                </tr>
                <tr>
                  <th scope="row">Check-out</th>
                  <td>{{ formatDate(draft.checkOut) }}</td>
                </tr>
                <tr>
                  <th scope="row">Guests</th>
                  <td>{{ draft.guests }}</td>
                </tr>
                <tr>
                  <th scope="row">
                    {{ formatMoney(chosen.nightly_price) }} × {{ plural(nights, 'night') }}
                  </th>
                  <td class="text-h6" data-test="review-total">{{ formatMoney(chosen.total) }}</td>
                </tr>
              </tbody>
            </v-table>
            <p class="text-body-2 text-medium-emphasis">
              We'll hold this room for 15 minutes while you pay. You won't be charged until you pay.
            </p>
            <FormAlerts :messages="holdErrors" />
          </v-card-text>
          <v-card-actions class="flex-wrap ga-2 pa-4">
            <v-btn variant="text" @click="goTo('room')">Back</v-btn>
            <v-spacer />
            <template v-if="session.isAuthenticated">
              <v-btn
                color="primary"
                size="large"
                :loading="hold.isPending.value"
                data-test="hold-room"
                @click="reserve"
              >
                Hold this room
              </v-btn>
            </template>
            <template v-else>
              <span class="text-body-2 text-medium-emphasis">
                Sign in to hold it. We'll bring you back here.
              </span>
              <v-btn color="primary" size="large" data-test="sign-in-to-hold" @click="reserve">
                Sign in to hold this room
              </v-btn>
            </template>
          </v-card-actions>
        </v-card>
      </section>
    </template>
  </div>
</template>

<style scoped>
.booking {
  max-width: 1100px;
}
</style>
