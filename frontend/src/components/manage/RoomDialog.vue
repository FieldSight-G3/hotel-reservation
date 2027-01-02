<script setup>
/**
 * Add a room, or edit one, with its photos (#10, ROOM-1). The parent shows it with `v-if` and
 * hides it on `close` or `saved`.
 */
import { computed, ref } from 'vue'

import FormAlerts from '@/components/FormAlerts.vue'
import RoomPhotos from '@/components/manage/RoomPhotos.vue'
import { useSaveRoom } from '@/composables/useRooms'
import { useRoomTypes } from '@/composables/useRoomTypes'
import { toFormErrors } from '@/utils/errors'

const props = defineProps({
  /** The room to edit, or `null` to add a new one. */
  room: { type: Object, default: null },
})
const emit = defineEmits(['close', 'saved'])

/** Matches the `number` column's length in the database. */
const NUMBER_MAX_LENGTH = 10

const form = ref({
  number: props.room?.number ?? '',
  floor: String(props.room?.floor ?? ''),
  roomType: props.room?.room_type ?? null,
  isActive: props.room?.is_active ?? true,
})
const errors = ref({ fields: {}, general: [] })
const save = useSaveRoom()
const roomTypes = useRoomTypes()
/** The room being edited. Set after adding one too, if some of its photos failed to upload. */
const current = ref(props.room)
const editing = computed(() => Boolean(current.value))
const photos = ref(null)
const uploadingPhotos = ref(false)
const busy = computed(() => save.isPending.value || uploadingPhotos.value)

const roomTypeChoices = computed(() =>
  (roomTypes.data.value ?? []).map((type) => ({
    title: `${type.name} (up to ${type.max_guests})`,
    value: type.id,
  })),
)

/** Check what the browser can check, so obvious mistakes don't wait for the server. */
function check(fields) {
  const found = {}
  if (!fields.number) found.number = ['Enter a room number.']
  if (!/^-?\d+$/.test(fields.floor)) found.floor = ['Enter the floor as a whole number.']
  if (fields.roomType == null) found.room_type = ['Choose a room type.']
  return found
}

function submit() {
  const fields = {
    ...form.value,
    number: form.value.number.trim(),
    floor: String(form.value.floor).trim(),
  }
  const found = check(fields)
  errors.value = { fields: found, general: [] }
  if (Object.keys(found).length) return
  save.mutate(
    {
      id: current.value?.id,
      number: fields.number,
      floor: Number(fields.floor),
      room_type: fields.roomType,
      is_active: fields.isActive,
    },
    {
      onSuccess: (saved) => finish(saved),
      onError: (error) => (errors.value = toFormErrors(error)),
    },
  )
}

/** Upload the photos chosen while adding the room, then close; stay open if any failed. */
async function finish(saved) {
  if (!current.value && photos.value?.hasQueued) {
    uploadingPhotos.value = true
    const failures = await photos.value.uploadQueued(saved.id)
    uploadingPhotos.value = false
    if (failures.length) {
      current.value = saved
      errors.value = {
        fields: {},
        general: [
          `Room ${saved.number} was added, but these photos weren't uploaded. Add them again below.`,
          ...failures,
        ],
      }
      return
    }
  }
  emit('saved', saved)
}

function close() {
  if (!busy.value) emit('close')
}
</script>

<template>
  <v-dialog :model-value="true" max-width="560" scrollable @update:model-value="close">
    <v-card data-test="room-dialog">
      <v-card-title tag="h2">
        {{ editing ? `Edit room ${current.number}` : 'Add room' }}
      </v-card-title>
      <v-form @submit.prevent="submit">
        <v-card-text>
          <FormAlerts :messages="errors.general" />
          <FormAlerts
            v-if="roomTypes.isError.value"
            :messages="['The room types couldn\'t be loaded. Close this and try again.']"
          />
          <div class="d-flex flex-wrap ga-4">
            <v-text-field
              v-model="form.number"
              label="Room number"
              :maxlength="NUMBER_MAX_LENGTH"
              class="flex-1-1"
              :error-messages="errors.fields.number"
              autofocus
              data-test="room-number"
            />
            <v-text-field
              v-model="form.floor"
              label="Floor"
              type="number"
              step="1"
              class="flex-1-1"
              :error-messages="errors.fields.floor"
              data-test="room-floor"
            />
          </div>
          <v-select
            v-model="form.roomType"
            label="Room type"
            :items="roomTypeChoices"
            :loading="roomTypes.isPending.value"
            :error-messages="errors.fields.room_type"
            :hint="
              !roomTypes.isPending.value && !roomTypeChoices.length
                ? 'No room types yet. Add one on the Room types tab first.'
                : ''
            "
            persistent-hint
            data-test="room-type"
          />
          <v-switch
            v-model="form.isActive"
            color="primary"
            label="Guests can book this room"
            :hint="form.isActive ? '' : 'Inactive rooms stay listed here but can\'t be booked.'"
            persistent-hint
            :error-messages="errors.fields.is_active"
            data-test="room-active"
          />
          <v-divider class="my-4" />
          <RoomPhotos ref="photos" :room-id="current?.id ?? null" />
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn variant="text" :disabled="busy" @click="close">Cancel</v-btn>
          <v-btn type="submit" color="primary" :loading="busy" data-test="save-room">
            {{ editing ? 'Save' : 'Add' }}
          </v-btn>
        </v-card-actions>
      </v-form>
    </v-card>
  </v-dialog>
</template>
