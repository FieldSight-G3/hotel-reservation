<script setup>
/**
 * One room type: what it offers, its nightly price, and whether it's free for
 * the guest's stay (#11). "Book this room" goes to the booking page's review step.
 *
 * The page works signed out and without dates. The booking page's stay and
 * filters stay in the URL query, so the link back to the rooms keeps them.
 */
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import FormAlerts from '@/components/FormAlerts.vue'
import StaySearchForm from '@/components/StaySearchForm.vue'
import { filterQuery, readFilters } from '@/booking/filters'
import { draftQuery, isStayValid, readDraft, unavailableReason } from '@/booking/stay'
import { useAvailability, useRoomType } from '@/composables/useBooking'
import { toFormErrors } from '@/utils/errors'
import { countNights, formatMoney, hotelToday, plural } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const today = hotelToday()

const roomType = useRoomType(() => route.params.id)
const room = computed(() => roomType.data.value)
const notFound = computed(() => roomType.error.value?.status === 404)
const loadErrors = computed(() =>
  roomType.isError.value ? toFormErrors(roomType.error.value).general : [],
)

const draft = computed(() => readDraft(route.query))
const filters = computed(() => readFilters(route.query))
const stayValid = computed(() => isStayValid(draft.value, today))
/** A stay from a link shows its problems straight away. */
const showStayErrors = computed(() => Boolean(route.query.check_in || route.query.check_out))

/** The form differs from the stay in the URL, so the answer isn't for it. */
const edited = ref(false)
const showAnswer = computed(() => stayValid.value && !edited.value)

const availability = useAvailability(draft, stayValid)
/** This room in the availability answer; missing once it's no longer offered. */
const option = computed(() =>
  availability.data.value?.find((item) => item.room_type_id === Number(route.params.id)),
)
const availabilityErrors = computed(() =>
  availability.isError.value ? toFormErrors(availability.error.value).general : [],
)
const nights = computed(() =>
  stayValid.value ? countNights(draft.value.checkIn, draft.value.checkOut) : 0,
)

/** Keep the stay in the URL in place, so the back button leaves the page. */
function checkStay(stay) {
  return router.replace({
    name: 'room-detail',
    params: { id: route.params.id },
    query: { ...draftQuery({ ...draft.value, ...stay }), ...filterQuery(filters.value) },
  })
}

const review = computed(() => ({
  name: 'booking',
  query: {
    ...draftQuery({ ...draft.value, roomTypeId: option.value?.room_type_id }, 'review'),
    ...filterQuery(filters.value),
  },
}))

/** The room step for this stay; the booking page asks for dates first if there are none. */
const backToRooms = computed(() => ({
  name: 'booking',
  query: { ...draftQuery(draft.value, 'room'), ...filterQuery(filters.value) },
}))
</script>

<template>
  <div class="room-detail mx-auto">
    <v-btn
      :to="backToRooms"
      variant="text"
      prepend-icon="mdi-arrow-left"
      class="mb-2"
      data-test="back-to-rooms"
    >
      Back to rooms
    </v-btn>

    <v-skeleton-loader v-if="roomType.isPending.value" type="article" />

    <v-alert v-else-if="notFound" type="info" variant="tonal" data-test="room-not-found">
      We couldn't find that room. It may no longer be offered.
    </v-alert>

    <!-- A loaded room stays on screen if a later reload fails. -->
    <template v-else-if="roomType.isError.value && !room">
      <FormAlerts :messages="loadErrors" />
      <v-btn variant="outlined" data-test="retry-room" @click="roomType.refetch()">Try again</v-btn>
    </template>

    <article v-else>
      <h1 class="text-h4 mb-2">{{ room.name }}</h1>
      <p class="text-medium-emphasis mb-4">
        <v-icon icon="mdi-account-multiple-outline" size="small" class="mr-1" />
        Sleeps up to {{ room.max_guests }}
      </p>
      <p v-if="room.description" class="mb-4">{{ room.description }}</p>
      <div v-if="room.amenities?.length" class="d-flex flex-wrap ga-1 mb-4" aria-label="Amenities">
        <v-chip v-for="amenity in room.amenities" :key="amenity" size="small" label>
          {{ amenity }}
        </v-chip>
      </div>
      <p class="text-h6 mb-4">
        {{ formatMoney(option?.nightly_price ?? room.nightly_price) }} a night
      </p>

      <StaySearchForm
        v-model:edited="edited"
        :check-in="draft.checkIn"
        :check-out="draft.checkOut"
        :guests="draft.guests"
        :show-errors="showStayErrors"
        submit-label="Check"
        @submit="checkStay"
      />

      <template v-if="showAnswer">
        <v-skeleton-loader v-if="availability.isPending.value" type="actions" />
        <template v-else-if="availability.isError.value">
          <FormAlerts :messages="availabilityErrors" />
          <v-btn variant="outlined" data-test="retry-stay" @click="availability.refetch()">
            Try again
          </v-btn>
        </template>
      </template>

      <!-- Always rendered, so screen readers hear the answer when it arrives. -->
      <div role="status">
        <p v-if="stayValid && edited" class="text-medium-emphasis" data-test="stay-edited">
          Press Check to see if it's free for these dates.
        </p>
        <template v-else-if="showAnswer && availability.isSuccess.value">
          <div
            v-if="option?.available"
            class="d-flex flex-wrap align-center ga-3"
            data-test="stay-available"
          >
            <span class="text-h6">
              Available: {{ formatMoney(option.total) }} for {{ plural(nights, 'night') }}
            </span>
            <v-spacer />
            <v-btn :to="review" color="primary" size="large" data-test="book-room">
              Book this room
            </v-btn>
          </div>
          <!-- Not a v-alert: its own alert role would talk over the status. -->
          <div v-else class="d-flex flex-wrap align-center ga-3" data-test="stay-unavailable">
            <span class="text-h6 text-warning">
              {{
                option ? unavailableReason(option, draft.guests) : 'This room is no longer offered'
              }}
            </span>
            <v-spacer />
            <v-btn :to="backToRooms" variant="outlined" data-test="other-rooms">
              See other rooms
            </v-btn>
          </div>
        </template>
      </div>
    </article>
  </div>
</template>

<style scoped>
.room-detail {
  max-width: 800px;
}
</style>
