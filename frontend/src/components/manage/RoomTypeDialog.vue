<script setup>
/**
 * Add a room type, or edit one (#10, ROOM-1 and ROOM-2b). The parent shows it with `v-if` and
 * hides it on `close` or `saved`.
 */
import { computed, ref } from 'vue'

import FormAlerts from '@/components/FormAlerts.vue'
import { useAmenities } from '@/composables/useAmenities'
import { useSaveRoomType } from '@/composables/useRoomTypes'
import { toFormErrors } from '@/utils/errors'

const props = defineProps({
  /** The room type to edit, or `null` to add a new one. */
  roomType: { type: Object, default: null },
})
const emit = defineEmits(['close', 'saved'])

/** Matches the `name` column's length in the database. */
const NAME_MAX_LENGTH = 100
/** Dollars with at most two decimal places, for example 129 or 129.50. */
const PRICE_PATTERN = /^\d+(\.\d{1,2})?$/

const form = ref({
  name: props.roomType?.name ?? '',
  description: props.roomType?.description ?? '',
  maxGuests: String(props.roomType?.max_guests ?? ''),
  nightlyPrice: props.roomType?.nightly_price ?? '',
  amenities: [...(props.roomType?.amenities ?? [])],
})
const errors = ref({ fields: {}, general: [] })
const save = useSaveRoomType()
const amenities = useAmenities()
const editing = computed(() => Boolean(props.roomType))

/** Every amenity to offer, keeping the room type's own even if the list didn't load. */
const amenityChoices = computed(() => {
  const names = new Set([
    ...(amenities.data.value ?? []).map((amenity) => amenity.name),
    ...form.value.amenities,
  ])
  return [...names].sort((a, b) => a.localeCompare(b))
})

/** Check what the browser can check, so obvious mistakes don't wait for the server. */
function check(fields) {
  const found = {}
  if (!fields.name) found.name = ['Enter a name.']
  const guests = Number(fields.maxGuests)
  if (!/^\d+$/.test(fields.maxGuests) || guests < 1) {
    found.max_guests = ['Enter a whole number of guests, 1 or more.']
  }
  if (!PRICE_PATTERN.test(fields.nightlyPrice)) {
    found.nightly_price = ['Enter a price in dollars, such as 129 or 129.50.']
  }
  return found
}

function submit() {
  const fields = {
    ...form.value,
    name: form.value.name.trim(),
    description: form.value.description.trim(),
    maxGuests: String(form.value.maxGuests).trim(),
    nightlyPrice: String(form.value.nightlyPrice).trim(),
  }
  const found = check(fields)
  errors.value = { fields: found, general: [] }
  if (Object.keys(found).length) return
  save.mutate(
    {
      id: props.roomType?.id,
      name: fields.name,
      description: fields.description,
      max_guests: Number(fields.maxGuests),
      nightly_price: Number(fields.nightlyPrice).toFixed(2),
      amenities: fields.amenities,
    },
    {
      onSuccess: (saved) => emit('saved', saved),
      onError: (error) => (errors.value = toFormErrors(error)),
    },
  )
}

function close() {
  if (!save.isPending.value) emit('close')
}
</script>

<template>
  <v-dialog :model-value="true" max-width="560" scrollable @update:model-value="close">
    <v-card data-test="room-type-dialog">
      <v-card-title tag="h2">{{
        editing ? `Edit ${roomType.name}` : 'Add room type'
      }}</v-card-title>
      <v-form @submit.prevent="submit">
        <v-card-text>
          <FormAlerts :messages="errors.general" />
          <v-text-field
            v-model="form.name"
            label="Name"
            :counter="NAME_MAX_LENGTH"
            :maxlength="NAME_MAX_LENGTH"
            :error-messages="errors.fields.name"
            autofocus
            data-test="room-type-name"
          />
          <v-textarea
            v-model="form.description"
            label="Description (optional)"
            rows="2"
            auto-grow
            :error-messages="errors.fields.description"
            data-test="room-type-description"
          />
          <div class="d-flex flex-wrap ga-4">
            <v-text-field
              v-model="form.maxGuests"
              label="Max guests"
              type="number"
              min="1"
              step="1"
              class="flex-1-1"
              :error-messages="errors.fields.max_guests"
              data-test="room-type-guests"
            />
            <v-text-field
              v-model="form.nightlyPrice"
              label="Nightly price"
              type="number"
              min="0"
              step="0.01"
              prefix="$"
              class="flex-1-1"
              :error-messages="errors.fields.nightly_price"
              data-test="room-type-price"
            />
          </div>

          <fieldset class="border-0 pa-0 ma-0" data-test="room-type-amenities">
            <legend class="text-subtitle-1 mb-1">Amenities</legend>
            <p v-if="amenities.isError.value" class="text-body-2 text-error mb-2">
              The amenity list couldn't be loaded, so only this room type's own are shown.
            </p>
            <p
              v-else-if="!amenities.isPending.value && !amenityChoices.length"
              class="text-body-2 text-medium-emphasis"
            >
              No amenities yet. Add them on the Amenities tab.
            </p>
            <div class="amenity-grid">
              <v-checkbox
                v-for="name in amenityChoices"
                :key="name"
                v-model="form.amenities"
                :label="name"
                :value="name"
                density="compact"
                hide-details
              />
            </div>
            <div
              v-if="errors.fields.amenities"
              class="text-body-2 text-error mt-1"
              data-test="amenities-error"
            >
              {{ errors.fields.amenities.join(' ') }}
            </div>
          </fieldset>
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn variant="text" :disabled="save.isPending.value" @click="close">Cancel</v-btn>
          <v-btn
            type="submit"
            color="primary"
            :loading="save.isPending.value"
            data-test="save-room-type"
          >
            {{ editing ? 'Save' : 'Add' }}
          </v-btn>
        </v-card-actions>
      </v-form>
    </v-card>
  </v-dialog>
</template>

<style scoped>
.amenity-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
}
</style>
