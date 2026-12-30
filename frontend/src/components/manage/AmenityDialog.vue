<script setup>
/**
 * Add an amenity, or rename one (#10). The parent shows it with `v-if` and hides it on `close`
 * or `saved`.
 */
import { computed, ref } from 'vue'

import FormAlerts from '@/components/FormAlerts.vue'
import { useSaveAmenity } from '@/composables/useAmenities'
import { toFormErrors } from '@/utils/errors'

const props = defineProps({
  /** The amenity to rename, or `null` to add a new one. */
  amenity: { type: Object, default: null },
})
const emit = defineEmits(['close', 'saved'])

/** Matches the `name` column's length in the database. */
const MAX_LENGTH = 100

const name = ref(props.amenity?.name ?? '')
const errors = ref({ fields: {}, general: [] })
const save = useSaveAmenity()
const editing = computed(() => Boolean(props.amenity))

function submit() {
  const trimmed = name.value.trim()
  errors.value = { fields: {}, general: [] }
  if (!trimmed) {
    errors.value.fields.name = ['Enter a name.']
    return
  }
  save.mutate(
    { id: props.amenity?.id, name: trimmed },
    {
      onSuccess: (saved) => emit('saved', saved),
      onError: (error) => (errors.value = readErrors(error)),
    },
  )
}

/** With one field, "check the highlighted fields" adds nothing to the message under it. */
function readErrors(error) {
  const result = toFormErrors(error)
  if (result.fields.name) result.general = []
  return result
}

function close() {
  if (!save.isPending.value) emit('close')
}
</script>

<template>
  <v-dialog :model-value="true" max-width="420" @update:model-value="close">
    <v-card data-test="amenity-dialog">
      <v-card-title tag="h2">{{ editing ? 'Rename amenity' : 'Add amenity' }}</v-card-title>
      <v-form @submit.prevent="submit">
        <v-card-text>
          <FormAlerts :messages="errors.general" />
          <v-text-field
            v-model="name"
            label="Name"
            :counter="MAX_LENGTH"
            :maxlength="MAX_LENGTH"
            :error-messages="errors.fields.name"
            autofocus
            data-test="amenity-name"
          />
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn variant="text" :disabled="save.isPending.value" @click="close">Cancel</v-btn>
          <v-btn
            type="submit"
            color="primary"
            :loading="save.isPending.value"
            data-test="save-amenity"
          >
            {{ editing ? 'Save' : 'Add' }}
          </v-btn>
        </v-card-actions>
      </v-form>
    </v-card>
  </v-dialog>
</template>
