<script setup>
/**
 * One room type in the booking results: what it offers, what the stay costs or
 * why it can't be booked, and a button to its detail page, where guests book it.
 */
import { computed } from 'vue'

import PhotoFlipper from '@/components/PhotoFlipper.vue'
import { unavailableReason } from '@/booking/stay'
import { formatMoney, plural } from '@/utils/format'

const props = defineProps({
  /** A room type from `GET /api/availability/`. */
  option: { type: Object, required: true },
  /** Nights in the stay. */
  nights: { type: Number, required: true },
  /** Guests in the stay. */
  guests: { type: Number, required: true },
  /** Route location of this room type's detail page. */
  detailsTo: { type: Object, required: true },
})

const titleId = computed(() => `room-type-${props.option.room_type_id}`)
</script>

<template>
  <v-card
    :aria-labelledby="titleId"
    :variant="option.available ? 'elevated' : 'outlined'"
    class="h-100 d-flex flex-column"
    data-test="room-option"
    tag="article"
  >
    <!-- A placeholder until the API sends room photos. -->
    <PhotoFlipper :name="option.room_type_name" icon="mdi-bed-outline" />
    <v-card-item>
      <v-card-title :id="titleId" tag="h3" class="text-title-large text-wrap ma-0">
        {{ option.room_type_name }}
      </v-card-title>
      <v-card-subtitle>
        <v-icon icon="mdi-account-multiple-outline" size="small" class="mr-1" />
        Sleeps up to {{ option.max_guests }}
      </v-card-subtitle>
    </v-card-item>

    <v-card-text class="flex-grow-1 pt-1">
      <p v-if="option.description" class="mt-0 mb-3">{{ option.description }}</p>
      <div v-if="option.amenities?.length" class="d-flex flex-wrap ga-1" aria-label="Amenities">
        <v-chip v-for="amenity in option.amenities" :key="amenity" size="small" label>
          {{ amenity }}
        </v-chip>
      </div>
    </v-card-text>

    <v-divider />

    <v-card-actions class="flex-wrap ga-2 pa-4">
      <div>
        <div class="text-body-2 text-medium-emphasis">
          {{ formatMoney(option.nightly_price) }} a night
        </div>
        <div v-if="option.available" class="text-h6" data-test="room-total">
          {{ formatMoney(option.total) }}
          <span class="text-body-2 text-medium-emphasis">for {{ plural(nights, 'night') }}</span>
        </div>
        <div v-else class="text-body-2 text-warning" data-test="room-unavailable-reason">
          {{ unavailableReason(option, guests) }}
        </div>
      </div>
      <v-spacer />
      <v-btn
        :to="detailsTo"
        :aria-label="`View details of ${option.room_type_name}`"
        :variant="option.available ? 'flat' : 'outlined'"
        color="primary"
        data-test="room-details"
      >
        View details
      </v-btn>
    </v-card-actions>
  </v-card>
</template>
