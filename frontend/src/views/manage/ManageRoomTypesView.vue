<script setup>
/**
 * Hotel Managers add, edit and delete room types: name, description, guest limit, nightly price
 * and amenities (#10, ROOM-1 and ROOM-2b). Guests book room types, so changes show in their search.
 */
import { ref } from 'vue'

import FormAlerts from '@/components/FormAlerts.vue'
import ManageTabs from '@/components/manage/ManageTabs.vue'
import RoomTypeDialog from '@/components/manage/RoomTypeDialog.vue'
import { useDeleteRoomType, useRoomTypes } from '@/composables/useRoomTypes'
import { toFormErrors } from '@/utils/errors'
import { formatMoney } from '@/utils/format'

const roomTypes = useRoomTypes()
const remove = useDeleteRoomType()

/** `{ roomType }` while the add/edit dialog is open; `roomType` is null when adding. */
const editing = ref(null)
/** The room type waiting for delete confirmation. */
const deleting = ref(null)
const deleteErrors = ref([])
/** What just changed, announced to screen readers. */
const notice = ref('')

function openAdd() {
  notice.value = ''
  editing.value = { roomType: null }
}

function openEdit(roomType) {
  notice.value = ''
  editing.value = { roomType }
}

function onSaved(saved) {
  notice.value = editing.value.roomType ? `${saved.name} saved.` : `${saved.name} added.`
  editing.value = null
}

function askDelete(roomType) {
  notice.value = ''
  deleteErrors.value = []
  deleting.value = roomType
}

function confirmDelete() {
  const roomType = deleting.value
  remove.mutate(roomType.id, {
    onSuccess: () => {
      notice.value = `${roomType.name} deleted.`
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
    <v-breadcrumbs :items="[{ title: 'Home', to: { name: 'home' } }, { title: 'Room types' }]" />
    <ManageTabs />
    <div class="d-flex flex-wrap align-center ga-2 mb-4">
      <h1 class="text-h4 mr-auto">Room types</h1>
      <v-btn color="primary" prepend-icon="mdi-plus" data-test="add-room-type" @click="openAdd">
        Add room type
      </v-btn>
    </div>
    <p class="text-medium-emphasis mb-4">
      What guests book: each has a guest limit, a nightly price and amenities.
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

    <v-skeleton-loader v-if="roomTypes.isPending.value" type="table-row@3" />

    <template v-else-if="roomTypes.isError.value">
      <FormAlerts :messages="toFormErrors(roomTypes.error.value).general" />
      <v-btn variant="tonal" data-test="retry-load" @click="roomTypes.refetch()">Try again</v-btn>
    </template>

    <v-alert v-else-if="!roomTypes.data.value.length" type="info" variant="tonal" data-test="empty">
      No room types yet.
    </v-alert>

    <v-card v-else>
      <v-table>
        <thead>
          <tr>
            <th scope="col">Name</th>
            <th scope="col" class="text-right">Max guests</th>
            <th scope="col" class="text-right">Nightly price</th>
            <th scope="col">Amenities</th>
            <th scope="col" class="text-right"><span class="d-sr-only">Actions</span></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="roomType in roomTypes.data.value" :key="roomType.id" data-test="room-type-row">
            <td>{{ roomType.name }}</td>
            <td class="text-right">{{ roomType.max_guests }}</td>
            <td class="text-right">{{ formatMoney(roomType.nightly_price) }}</td>
            <td class="text-medium-emphasis">
              {{ roomType.amenities.length ? roomType.amenities.join(', ') : 'None' }}
            </td>
            <td class="text-right text-no-wrap">
              <v-btn
                variant="text"
                size="small"
                :aria-label="`Edit ${roomType.name}`"
                data-test="edit"
                @click="openEdit(roomType)"
              >
                Edit
              </v-btn>
              <v-btn
                variant="text"
                size="small"
                color="error"
                :aria-label="`Delete ${roomType.name}`"
                data-test="delete"
                @click="askDelete(roomType)"
              >
                Delete
              </v-btn>
            </td>
          </tr>
        </tbody>
      </v-table>
    </v-card>

    <RoomTypeDialog
      v-if="editing"
      :room-type="editing.roomType"
      @close="editing = null"
      @saved="onSaved"
    />

    <v-dialog :model-value="Boolean(deleting)" max-width="420" @update:model-value="closeDelete">
      <v-card v-if="deleting" data-test="delete-dialog">
        <v-card-title tag="h2">Delete {{ deleting.name }}?</v-card-title>
        <v-card-text>
          <FormAlerts :messages="deleteErrors" />
          Guests won't be able to book it. A room type that still has rooms can't be deleted.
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
