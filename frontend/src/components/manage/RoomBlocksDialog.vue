<script setup>
/**
 * Close a room for some dates, such as for repairs, and see or remove its blocks (#10, ROOM-2c).
 * The parent shows it with `v-if` and hides it on `close`.
 */
import { ref } from 'vue'

import FormAlerts from '@/components/FormAlerts.vue'
import { useAddRoomBlock, useRemoveRoomBlock, useRoomBlocks } from '@/composables/useRoomBlocks'
import { toFormErrors } from '@/utils/errors'
import { countNights, formatDate, hotelToday, plural } from '@/utils/format'

const props = defineProps({
  /** The room to block. */
  room: { type: Object, required: true },
})
const emit = defineEmits(['close'])

/** Matches the `reason` column's length in the database. */
const REASON_MAX_LENGTH = 200

const today = hotelToday()
const blocks = useRoomBlocks(props.room.id)
const add = useAddRoomBlock(props.room.id)
const remove = useRemoveRoomBlock(props.room.id)

const form = ref({ start: '', end: '', reason: '' })
const errors = ref({ fields: {}, general: [] })
const removeErrors = ref([])
/** What just changed, announced to screen readers. */
const notice = ref('')

function describe(block) {
  const nights = countNights(block.start_date, block.end_date)
  return `${formatDate(block.start_date)} to ${formatDate(block.end_date)} (${plural(nights, 'night')})`
}

/** Check what the browser can check, so obvious mistakes don't wait for the server. */
function check({ start, end }) {
  const found = {}
  if (!start) found.start_date = ['Choose the first closed night.']
  else if (start < today) found.start_date = ["The start date can't be in the past."]
  if (!end) found.end_date = ['Choose the date it reopens.']
  else if (start && end <= start) found.end_date = ['The end date must be after the start date.']
  return found
}

function submit() {
  notice.value = ''
  removeErrors.value = []
  const found = check(form.value)
  errors.value = { fields: found, general: [] }
  if (Object.keys(found).length) return
  const block = {
    start_date: form.value.start,
    end_date: form.value.end,
    reason: form.value.reason.trim(),
  }
  add.mutate(block, {
    onSuccess: (saved) => {
      notice.value = `Room ${props.room.number} is closed ${describe(saved)}.`
      form.value = { start: '', end: '', reason: '' }
    },
    onError: (error) => (errors.value = toFormErrors(error)),
  })
}

function removeBlock(block) {
  notice.value = ''
  removeErrors.value = []
  remove.mutate(block.id, {
    onSuccess: () => (notice.value = `Room ${props.room.number} can be booked ${describe(block)}.`),
    onError: (error) => (removeErrors.value = toFormErrors(error).general),
  })
}

function close() {
  if (!add.isPending.value && !remove.isPending.value) emit('close')
}
</script>

<template>
  <v-dialog :model-value="true" max-width="560" scrollable @update:model-value="close">
    <v-card data-test="blocks-dialog">
      <v-card-title tag="h2">Block dates for room {{ room.number }}</v-card-title>
      <v-card-text>
        <p class="text-medium-emphasis mb-4">
          Guests can't book a blocked room on those nights. Existing bookings are never moved, so
          dates with a booking can't be blocked.
        </p>

        <v-alert
          v-if="notice"
          type="success"
          variant="tonal"
          density="compact"
          class="mb-4"
          role="status"
          data-test="blocks-notice"
        >
          {{ notice }}
        </v-alert>

        <h3 class="text-subtitle-1 font-weight-medium mb-2">Current and upcoming blocks</h3>
        <v-skeleton-loader v-if="blocks.isPending.value" type="list-item@2" />
        <template v-else-if="blocks.isError.value">
          <FormAlerts :messages="toFormErrors(blocks.error.value).general" />
          <v-btn variant="tonal" size="small" data-test="retry-blocks" @click="blocks.refetch()">
            Try again
          </v-btn>
        </template>
        <p
          v-else-if="!blocks.data.value.length"
          class="text-body-2 text-medium-emphasis"
          data-test="no-blocks"
        >
          No blocks. Guests can book this room whenever it's free.
        </p>
        <template v-else>
          <FormAlerts :messages="removeErrors" />
          <v-list density="compact" class="py-0">
            <v-list-item
              v-for="block in blocks.data.value"
              :key="block.id"
              :title="describe(block)"
              :subtitle="block.reason || 'No reason given'"
              class="px-0"
              data-test="block-row"
            >
              <template #append>
                <v-btn
                  variant="text"
                  size="small"
                  color="error"
                  :disabled="remove.isPending.value"
                  :aria-label="`Remove the block ${describe(block)}`"
                  data-test="remove-block"
                  @click="removeBlock(block)"
                >
                  Remove
                </v-btn>
              </template>
            </v-list-item>
          </v-list>
        </template>

        <v-divider class="my-4" />

        <h3 class="text-subtitle-1 font-weight-medium mb-2">Add a block</h3>
        <v-form @submit.prevent="submit">
          <FormAlerts :messages="errors.general" />
          <div class="d-flex flex-wrap ga-4">
            <v-text-field
              v-model="form.start"
              label="First closed night"
              type="date"
              :min="today"
              class="flex-1-1"
              :error-messages="errors.fields.start_date"
              data-test="block-start"
            />
            <v-text-field
              v-model="form.end"
              label="Reopens on"
              type="date"
              :min="form.start || today"
              class="flex-1-1"
              hint="Guests can check in from this date."
              persistent-hint
              :error-messages="errors.fields.end_date"
              data-test="block-end"
            />
          </div>
          <v-text-field
            v-model="form.reason"
            label="Reason (optional)"
            placeholder="For example, repainting"
            :counter="REASON_MAX_LENGTH"
            :maxlength="REASON_MAX_LENGTH"
            :error-messages="errors.fields.reason"
            data-test="block-reason"
          />
          <div class="d-flex justify-end">
            <v-btn
              type="submit"
              color="primary"
              :loading="add.isPending.value"
              data-test="add-block"
            >
              Block these dates
            </v-btn>
          </div>
        </v-form>
      </v-card-text>
      <v-card-actions>
        <v-spacer />
        <v-btn variant="text" @click="close">Done</v-btn>
      </v-card-actions>
    </v-card>
  </v-dialog>
</template>
