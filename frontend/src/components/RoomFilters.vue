<script setup>
/**
 * Filters for the booking page's room step. Emits `update:modelValue` with a
 * whole new filters object; the rules are in `@/booking/filters`.
 */
import { computed } from 'vue'

import { NO_FILTERS, SORTS, isFiltering } from '@/booking/filters'
import { formatMoney } from '@/utils/format'

const props = defineProps({
  /** The current filters. */
  modelValue: { type: Object, required: true },
  /** Amenities to offer as chips. */
  amenities: { type: Array, default: () => [] },
  /** The price filter's range, in whole dollars. */
  priceMin: { type: Number, default: 0 },
  priceMax: { type: Number, default: 0 },
})

const emit = defineEmits(['update:modelValue'])

function change(changes) {
  emit('update:modelValue', { ...props.modelValue, ...changes })
}

const showPrice = computed(() => props.priceMax > props.priceMin)
const price = computed(() =>
  Math.min(Math.max(props.modelValue.maxPrice ?? props.priceMax, props.priceMin), props.priceMax),
)
const priceLabel = computed(() =>
  props.modelValue.maxPrice === null
    ? 'Any nightly price'
    : `Up to ${formatMoney(props.modelValue.maxPrice)} a night`,
)

function setPrice(value) {
  // The top of the slider means "any price", so a room type added later isn't hidden.
  change({ maxPrice: value >= props.priceMax ? null : value })
}

function clear() {
  emit('update:modelValue', { ...NO_FILTERS, sort: props.modelValue.sort })
}
</script>

<template>
  <v-sheet class="pa-4 mb-4 rounded" border data-test="room-filters">
    <div class="d-flex flex-wrap align-center ga-4">
      <v-select
        :model-value="modelValue.sort"
        :items="SORTS"
        label="Sort by"
        density="compact"
        hide-details
        class="filters__sort"
        data-test="sort"
        @update:model-value="change({ sort: $event })"
      />
      <v-switch
        :model-value="modelValue.availableOnly"
        label="Available only"
        color="primary"
        density="compact"
        hide-details
        inset
        data-test="available-only"
        @update:model-value="change({ availableOnly: Boolean($event) })"
      />
      <div v-if="showPrice" class="filters__price">
        <div class="text-body-2" data-test="price-label">{{ priceLabel }}</div>
        <v-slider
          :model-value="price"
          :min="priceMin"
          :max="priceMax"
          :step="10"
          color="primary"
          density="compact"
          hide-details
          aria-label="Highest nightly price"
          data-test="max-price"
          @update:model-value="setPrice"
        />
      </div>
      <v-spacer />
      <v-btn
        v-if="isFiltering(modelValue)"
        variant="text"
        prepend-icon="mdi-filter-remove-outline"
        data-test="clear-filters"
        @click="clear"
      >
        Clear filters
      </v-btn>
    </div>

    <div v-if="amenities.length" class="mt-3">
      <div id="amenity-filter-label" class="text-body-2 mb-1">Amenities</div>
      <v-chip-group
        :model-value="modelValue.amenities"
        multiple
        column
        filter
        selected-class="text-primary"
        aria-labelledby="amenity-filter-label"
        data-test="amenity-filter"
        @update:model-value="change({ amenities: [...$event].sort() })"
      >
        <v-chip
          v-for="amenity in amenities"
          :key="amenity"
          :value="amenity"
          variant="outlined"
          size="small"
          :data-test="`amenity-${amenity}`"
        >
          {{ amenity }}
        </v-chip>
      </v-chip-group>
    </div>
  </v-sheet>
</template>

<style scoped>
.filters__sort {
  min-width: 200px;
  max-width: 240px;
}

.filters__price {
  min-width: 220px;
  flex: 1 1 220px;
  max-width: 320px;
}
</style>
