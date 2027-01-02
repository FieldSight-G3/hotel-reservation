<script setup>
/**
 * A room's photos inside the room dialog (#10). For a saved room each change goes to the server
 * straight away. For a new room the photos wait in a list, and the dialog calls
 * `uploadQueued(roomId)` once the room exists.
 */
import { computed, onBeforeUnmount, ref } from 'vue'

import FormAlerts from '@/components/FormAlerts.vue'
import {
  PHOTO_RULES,
  useRemoveRoomImage,
  useRoomImages,
  useUploadRoomImage,
} from '@/composables/useRoomImages'
import { toFormErrors } from '@/utils/errors'

const props = defineProps({
  /** The saved room's id, or `null` while adding a room. */
  roomId: { type: Number, default: null },
})

const images = useRoomImages(() => props.roomId)
const upload = useUploadRoomImage()
const remove = useRemoveRoomImage()

/** Photos chosen for a room that isn't saved yet: `{ key, file, altText, preview }`. */
const queued = ref([])
const chosen = ref(null)
const altText = ref('')
const errors = ref({ fields: {}, general: [] })
const removeErrors = ref([])
let nextKey = 1

const saved = computed(() => props.roomId != null)
/** What the room has, or will have once saved, as `{ key, url, altText }`. */
const shown = computed(() =>
  saved.value
    ? (images.data.value ?? []).map((photo) => ({
        key: photo.id,
        id: photo.id,
        url: photo.url,
        altText: photo.alt_text,
      }))
    : queued.value.map((photo) => ({ key: photo.key, url: photo.preview, altText: photo.altText })),
)
const full = computed(() => shown.value.length >= PHOTO_RULES.maxPerRoom)
const busy = computed(() => upload.isPending.value || remove.isPending.value)

/** Vuetify gives one file or a list, depending on its version. */
function chosenFile() {
  return Array.isArray(chosen.value) ? chosen.value[0] : chosen.value
}

/** Check what the browser can check, so a wrong file doesn't wait for the server. */
function check(file, description) {
  const found = {}
  if (!file) found.image = ['Choose a photo.']
  else if (!PHOTO_RULES.types.includes(file.type))
    found.image = ['Choose a JPEG, PNG or WebP photo.']
  else if (file.size > PHOTO_RULES.maxBytes) found.image = ['The photo must be 5 MB or smaller.']
  if (!description) found.alt_text = ["Describe the photo for guests who can't see it."]
  return found
}

function addPhoto() {
  removeErrors.value = []
  const file = chosenFile()
  const description = altText.value.trim()
  const found = check(file, description)
  errors.value = { fields: found, general: [] }
  if (Object.keys(found).length) return

  if (!saved.value) {
    const preview = URL.createObjectURL?.(file) ?? ''
    queued.value.push({ key: nextKey++, file, altText: description, preview })
    clearForm()
    return
  }
  upload.mutate(
    { roomId: props.roomId, file, altText: description },
    {
      onSuccess: clearForm,
      onError: (error) => (errors.value = toFormErrors(error)),
    },
  )
}

function clearForm() {
  chosen.value = null
  altText.value = ''
}

function removePhoto(photo) {
  removeErrors.value = []
  if (!saved.value) {
    const index = queued.value.findIndex((item) => item.key === photo.key)
    if (index >= 0) URL.revokeObjectURL?.(queued.value.splice(index, 1)[0].preview)
    return
  }
  remove.mutate(
    { roomId: props.roomId, imageId: photo.id },
    { onError: (error) => (removeErrors.value = toFormErrors(error).general) },
  )
}

/**
 * Upload the photos chosen before the room existed, one at a time.
 * @param {number} roomId The room just created.
 * @returns {Promise<string[]>} A message per photo that failed; empty when all went up.
 */
async function uploadQueued(roomId) {
  const failures = []
  // The loop walks the list as it was; each upload replaces `queued` with a new, shorter list.
  for (const photo of queued.value) {
    try {
      await upload.mutateAsync({ roomId, file: photo.file, altText: photo.altText })
      URL.revokeObjectURL?.(photo.preview)
      queued.value = queued.value.filter((item) => item.key !== photo.key)
    } catch (error) {
      const { fields, general } = toFormErrors(error)
      const reason = Object.values(fields).flat()[0] ?? general[0]
      failures.push(`${photo.file.name}: ${reason}`)
    }
  }
  return failures
}

defineExpose({ uploadQueued, hasQueued: computed(() => queued.value.length > 0) })

onBeforeUnmount(() => {
  for (const photo of queued.value) URL.revokeObjectURL?.(photo.preview)
})
</script>

<template>
  <fieldset class="border-0 pa-0 ma-0" data-test="room-photos">
    <legend class="text-subtitle-1 mb-1">Photos</legend>
    <p class="text-body-2 text-medium-emphasis mb-3">
      Show guests what the room looks like. The first photo is the cover.
      <template v-if="saved">Photo changes are saved right away.</template>
      <template v-else>They're uploaded when you add the room.</template>
    </p>

    <template v-if="saved && images.isError.value">
      <FormAlerts :messages="toFormErrors(images.error.value).general" />
      <v-btn variant="tonal" size="small" class="mb-3" @click="images.refetch()">Try again</v-btn>
    </template>
    <v-skeleton-loader v-else-if="saved && images.isPending.value" type="image" height="96" />

    <FormAlerts :messages="removeErrors" />
    <div v-if="shown.length" class="photo-grid mb-3">
      <figure v-for="(photo, index) in shown" :key="photo.key" class="photo ma-0" data-test="photo">
        <img :src="photo.url" :alt="photo.altText" class="photo-img rounded" />
        <figcaption class="text-caption d-flex align-center ga-1">
          <v-chip v-if="index === 0" size="x-small" label color="primary">Cover</v-chip>
          <span class="text-truncate flex-1-1">{{ photo.altText }}</span>
          <v-btn
            icon="mdi-close"
            variant="text"
            size="x-small"
            :disabled="busy"
            :aria-label="`Remove the photo: ${photo.altText}`"
            data-test="remove-photo"
            @click="removePhoto(photo)"
          />
        </figcaption>
      </figure>
    </div>

    <p v-if="full" class="text-body-2 text-medium-emphasis" data-test="photos-full">
      This room has {{ PHOTO_RULES.maxPerRoom }} photos, the most allowed. Remove one to add
      another.
    </p>
    <template v-else>
      <FormAlerts :messages="errors.general" />
      <v-file-input
        v-model="chosen"
        label="Photo"
        :accept="PHOTO_RULES.types.join(',')"
        prepend-icon=""
        prepend-inner-icon="mdi-camera-outline"
        hint="JPEG, PNG or WebP, up to 5 MB."
        persistent-hint
        :error-messages="errors.fields.image"
        data-test="photo-file"
      />
      <div class="d-flex flex-wrap align-start ga-2 mt-2">
        <v-text-field
          v-model="altText"
          label="Describe the photo"
          placeholder="For example, queen bed by the window"
          :counter="PHOTO_RULES.altTextMaxLength"
          :maxlength="PHOTO_RULES.altTextMaxLength"
          class="flex-1-1"
          :error-messages="errors.fields.alt_text"
          data-test="photo-alt"
          @keydown.enter.prevent="addPhoto"
        />
        <v-btn
          variant="tonal"
          class="mt-2"
          :loading="upload.isPending.value && saved"
          :disabled="busy"
          data-test="add-photo"
          @click="addPhoto"
        >
          Add photo
        </v-btn>
      </div>
    </template>
  </fieldset>
</template>

<style scoped>
.photo-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(120px, 1fr));
  gap: 12px;
}
.photo {
  min-width: 0;
}
.photo-img {
  width: 100%;
  aspect-ratio: 4 / 3;
  object-fit: cover;
  display: block;
}
</style>
