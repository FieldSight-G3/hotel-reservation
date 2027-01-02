<script setup>
/**
 * Hotel Managers add, rename and delete amenities such as Wi-Fi (#10, ROOM-2b). Room types
 * pick from this list.
 */
import { ref } from 'vue'

import FormAlerts from '@/components/FormAlerts.vue'
import AmenityDialog from '@/components/manage/AmenityDialog.vue'
import ManageTabs from '@/components/manage/ManageTabs.vue'
import { useAmenities, useDeleteAmenity } from '@/composables/useAmenities'
import { toFormErrors } from '@/utils/errors'

const amenities = useAmenities()
const remove = useDeleteAmenity()

/** `{ amenity }` while the add/rename dialog is open; `amenity` is null when adding. */
const editing = ref(null)
/** The amenity waiting for delete confirmation. */
const deleting = ref(null)
const deleteErrors = ref([])
/** What just changed, announced to screen readers. */
const notice = ref('')

function openAdd() {
  notice.value = ''
  editing.value = { amenity: null }
}

function openRename(amenity) {
  notice.value = ''
  editing.value = { amenity }
}

function onSaved(saved) {
  notice.value = editing.value.amenity ? `${saved.name} saved.` : `${saved.name} added.`
  editing.value = null
}

function askDelete(amenity) {
  notice.value = ''
  deleteErrors.value = []
  deleting.value = amenity
}

function confirmDelete() {
  const amenity = deleting.value
  remove.mutate(amenity.id, {
    onSuccess: () => {
      notice.value = `${amenity.name} deleted.`
      deleting.value = null
    },
    onError: (error) => (deleteErrors.value = toFormErrors(error).general),
  })
}

function closeDelete() {
  if (!remove.isPending.value) deleting.value = null
}
</script>

<template>
  <div>
    <v-breadcrumbs :items="[{ title: 'Home', to: { name: 'home' } }, { title: 'Amenities' }]" />
    <ManageTabs />
    <div class="d-flex flex-wrap align-center ga-2 mb-4">
      <h1 class="text-h4 mr-auto">Amenities</h1>
      <v-btn color="primary" prepend-icon="mdi-plus" data-test="add-amenity" @click="openAdd">
        Add amenity
      </v-btn>
    </div>
    <p class="text-medium-emphasis mb-4">
      Features such as Wi-Fi or a pool. Room types choose from this list.
    </p>

    <v-alert
      v-if="notice"
      type="success"
      variant="tonal"
      class="mb-4"
      role="status"
      closable
      data-test="notice"
      @click:close="notice = ''"
    >
      {{ notice }}
    </v-alert>

    <v-skeleton-loader v-if="amenities.isPending.value" type="table-row@3" />

    <template v-else-if="amenities.isError.value">
      <FormAlerts :messages="toFormErrors(amenities.error.value).general" />
      <v-btn variant="tonal" data-test="retry-load" @click="amenities.refetch()">Try again</v-btn>
    </template>

    <v-alert v-else-if="!amenities.data.value.length" type="info" variant="tonal" data-test="empty">
      No amenities yet.
    </v-alert>

    <v-card v-else>
      <v-table>
        <thead>
          <tr>
            <th scope="col">Name</th>
            <th scope="col" class="text-right"><span class="d-sr-only">Actions</span></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="amenity in amenities.data.value" :key="amenity.id" data-test="amenity-row">
            <td>{{ amenity.name }}</td>
            <td class="text-right text-no-wrap">
              <v-btn
                variant="text"
                size="small"
                :aria-label="`Rename ${amenity.name}`"
                data-test="rename"
                @click="openRename(amenity)"
              >
                Rename
              </v-btn>
              <v-btn
                variant="text"
                size="small"
                color="error"
                :aria-label="`Delete ${amenity.name}`"
                data-test="delete"
                @click="askDelete(amenity)"
              >
                Delete
              </v-btn>
            </td>
          </tr>
        </tbody>
      </v-table>
    </v-card>

    <AmenityDialog
      v-if="editing"
      :amenity="editing.amenity"
      @close="editing = null"
      @saved="onSaved"
    />

    <v-dialog :model-value="Boolean(deleting)" max-width="420" @update:model-value="closeDelete">
      <v-card v-if="deleting" data-test="delete-dialog">
        <v-card-title tag="h2">Delete {{ deleting.name }}?</v-card-title>
        <v-card-text>
          <FormAlerts :messages="deleteErrors" />
          Room types that list it will stop showing it.
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn variant="text" :disabled="remove.isPending.value" @click="closeDelete">
            Keep it
          </v-btn>
          <v-btn
            color="error"
            :loading="remove.isPending.value"
            data-test="confirm-delete"
            @click="confirmDelete"
          >
            Delete
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </div>
</template>
