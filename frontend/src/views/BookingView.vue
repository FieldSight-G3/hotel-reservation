<script setup>
/**
 * The rooms for a stay, then review and hold. Guests come from the home page's search, and can
 * change the stay above the rooms. They pick a room on its own page, which leads to review.
 *
 * Every choice is kept in the URL query (see `@/booking/stay`), so the rooms work signed out, and
 * a guest who signs in at review comes back to it with nothing lost. Holding the room needs an
 * account.
 */
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import FormAlerts from '@/components/FormAlerts.vue'
import RoomFilters from '@/components/RoomFilters.vue'
import RoomTypeOption from '@/components/RoomTypeOption.vue'
import StaySearchForm from '@/components/StaySearchForm.vue'
import {
  NO_FILTERS,
  amenityChoices,
  applyFilters,
  filterQuery,
  isFiltering,
  priceRange,
  readFilters,
} from '@/booking/filters'
import { currentStep, draftQuery, isStayValid, readDraft } from '@/booking/stay'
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
const stayValid = computed(() => isStayValid(draft.value, today))
const nights = computed(() =>
  draft.value.checkIn && draft.value.checkOut
    ? countNights(draft.value.checkIn, draft.value.checkOut)
    : 0,
)

/** A message carried back to the rooms, such as "that room was just taken". */
const notice = ref('')

/** Room filters, kept in the URL next to the draft so every step carries them. */
const filters = computed(() => readFilters(route.query))

function goTo(nextStep, changes = {}) {
  return router.push({
    name: 'booking',
    query: {
      ...draftQuery({ ...draft.value, ...changes }, nextStep),
      ...filterQuery(filters.value),
    },
  })
}

// The rooms, with the stay's search above them.
const showStayErrors = Boolean(route.query.check_in || route.query.check_out)

function submitStay(stay) {
  notice.value = ''
  goTo('room', stay)
}

const availability = useAvailability(draft, stayValid)
const options = computed(() => availability.data.value ?? [])
const anyAvailable = computed(() => options.value.some((option) => option.available))
const shownOptions = computed(() => applyFilters(options.value, filters.value))
const amenities = computed(() => amenityChoices(options.value))
const prices = computed(() => priceRange(options.value))

/** Change filters in place, so the back button skips each tweak. */
function setFilters(next) {
  return router.replace({
    name: 'booking',
    query: { ...draftQuery(draft.value, step.value), ...filterQuery(next) },
  })
}

function clearFilters() {
  return setFilters({ ...NO_FILTERS, sort: filters.value.sort })
}
const availabilityErrors = computed(() =>
  availability.isError.value ? toFormErrors(availability.error.value).general : [],
)

/** The room type's own page, carrying the stay and filters. */
function detailsTo(option) {
  return {
    name: 'room-detail',
    params: { id: String(option.room_type_id) },
    query: { ...draftQuery(draft.value), ...filterQuery(filters.value) },
  }
}

// Review and hold.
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
    <h1 class="text-headline-small mb-4">
      {{ step === 'review' ? 'Review and hold' : 'Choose a room' }}
    </h1>

    <v-card v-if="step === 'room'" class="px-4 pt-4 mb-4">
      <StaySearchForm
        :check-in="draft.checkIn"
        :check-out="draft.checkOut"
        :guests="draft.guests"
        :show-errors="showStayErrors"
        submit-label="Search rooms"
        @submit="submitStay"
      />
    </v-card>

    <p v-if="!stayValid" class="text-medium-emphasis" data-test="pick-dates">
      Pick your dates to see which rooms are free.
    </p>

    <template v-else>
      <!-- Names the stay the rooms or review are for, even while the search is being edited. -->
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
        <template v-if="step === 'review'">
          <v-spacer />
          <v-btn variant="text" size="small" data-test="change-stay" @click="goTo('room')">
            Change
          </v-btn>
        </template>
      </v-sheet>

      <section v-if="step === 'room'" data-test="step-room" aria-label="Rooms">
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
          </v-alert>

          <RoomFilters
            v-if="options.length"
            :model-value="filters"
            :amenities="amenities"
            :price-min="prices.min"
            :price-max="prices.max"
            @update:model-value="setFilters"
          />

          <p
            v-if="isFiltering(filters) && shownOptions.length"
            class="text-body-2 text-medium-emphasis mb-3"
            data-test="filter-count"
          >
            Showing {{ shownOptions.length }} of {{ plural(options.length, 'room type') }}
          </p>

          <v-alert
            v-if="options.length && !shownOptions.length"
            type="info"
            variant="tonal"
            class="mb-4"
            data-test="no-matches"
          >
            No room types match these filters.
            <template #append>
              <v-btn variant="text" @click="clearFilters">Clear filters</v-btn>
            </template>
          </v-alert>

          <v-row>
            <v-col
              v-for="option in shownOptions"
              :key="option.room_type_id"
              cols="12"
              sm="6"
              lg="4"
            >
              <RoomTypeOption
                :option="option"
                :nights="nights"
                :guests="draft.guests"
                :details-to="detailsTo(option)"
              />
            </v-col>
          </v-row>
        </template>
      </section>

      <section v-else data-test="step-review" aria-label="Review">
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
            <v-card-title tag="h2">{{ chosen.room_type_name }}</v-card-title>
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
