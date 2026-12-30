<script setup>
/**
 * One room type: what it offers and its nightly price (#11).
 *
 * The page works signed out and without dates. The booking page's stay and
 * filters stay in the URL query, so the link back to the rooms keeps them.
 */
import { computed } from 'vue'
import { useRoute } from 'vue-router'

import FormAlerts from '@/components/FormAlerts.vue'
import { filterQuery, readFilters } from '@/booking/filters'
import { draftQuery, readDraft } from '@/booking/stay'
import { useRoomType } from '@/composables/useBooking'
import { toFormErrors } from '@/utils/errors'
import { formatMoney } from '@/utils/format'

const route = useRoute()

const roomType = useRoomType(() => route.params.id)
const room = computed(() => roomType.data.value)
const notFound = computed(() => roomType.error.value?.status === 404)
const loadErrors = computed(() =>
  roomType.isError.value ? toFormErrors(roomType.error.value).general : [],
)

/** The room step for this stay; the booking page asks for dates first if there are none. */
const backToRooms = computed(() => ({
  name: 'booking',
  query: {
    ...draftQuery(readDraft(route.query), 'room'),
    ...filterQuery(readFilters(route.query)),
  },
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
      <p class="text-h6">{{ formatMoney(room.nightly_price) }} a night</p>
    </article>
  </div>
</template>

<style scoped>
.room-detail {
  max-width: 800px;
}
</style>
