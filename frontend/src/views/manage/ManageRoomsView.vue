<script setup>
/**
 * Hotel Managers add, edit, deactivate and delete rooms (#10, ROOM-1), and block a room's dates
 * (ROOM-2c). Inactive rooms stay listed here but guests can't book them. A room with
 * reservations can't be deleted, only deactivated.
 */
import { computed, ref } from 'vue'

import FormAlerts from '@/components/FormAlerts.vue'
import ManageTabs from '@/components/manage/ManageTabs.vue'
import RoomBlocksDialog from '@/components/manage/RoomBlocksDialog.vue'
import RoomDialog from '@/components/manage/RoomDialog.vue'
import { useDeleteRoom, useRooms, useSaveRoom } from '@/composables/useRooms'
import { toFormErrors } from '@/utils/errors'

const rooms = useRooms()
const toggle = useSaveRoom()
const remove = useDeleteRoom()

const STATUS_FILTERS = [
  { title: 'All', value: 'all' },
  { title: 'Active', value: 'active' },
  { title: 'Inactive', value: 'inactive' },
]

/** The room type id to show, or null for every type. */
const typeFilter = ref(null)
const statusFilter = ref('all')

/** `{ room }` while the add/edit dialog is open; `room` is null when adding. */
const editing = ref(null)
/** The room waiting for delete confirmation. */
const deleting = ref(null)
const deleteErrors = ref([])
/** What just changed, announced to screen readers. */
const notice = ref('')
/** Why making a room active or inactive from the table failed. */
const toggleErrors = ref([])

/** The room types that have rooms, for the filter. */
const typeChoices = computed(() => {
  const types = new Map()
  for (const room of rooms.data.value ?? []) types.set(room.room_type, room.room_type_name)
  return [...types]
    .map(([value, title]) => ({ value, title }))
    .sort((a, b) => a.title.localeCompare(b.title))
})

const shown = computed(() =>
  (rooms.data.value ?? []).filter(
    (room) =>
      (typeFilter.value == null || room.room_type === typeFilter.value) &&
      (statusFilter.value === 'all' || room.is_active === (statusFilter.value === 'active')),
  ),
)

function clearMessages() {
  notice.value = ''
  toggleErrors.value = []
}

function openAdd() {
  clearMessages()
  editing.value = { room: null }
}

function openEdit(room) {
  clearMessages()
  editing.value = { room }
}

function onSaved(saved) {
  notice.value = editing.value.room ? `Room ${saved.number} saved.` : `Room ${saved.number} added.`
  editing.value = null
}

/** The room whose blocks dialog is open. */
const blocking = ref(null)

function openBlocks(room) {
  clearMessages()
  blocking.value = room
}

function setActive(room, isActive) {
  clearMessages()
  toggle.mutate(
    { id: room.id, is_active: isActive },
    {
      onSuccess: () =>
        (notice.value = isActive
          ? `Room ${room.number} can be booked again.`
          : `Room ${room.number} is inactive. Guests can't book it.`),
      onError: (error) => (toggleErrors.value = toFormErrors(error).general),
    },
  )
}

function askDelete(room) {
  clearMessages()
  deleteErrors.value = []
  deleting.value = room
}

function confirmDelete() {
  const room = deleting.value
  remove.mutate(room.id, {
    onSuccess: () => {
      notice.value = `Room ${room.number} deleted.`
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
    <v-breadcrumbs :items="[{ title: 'Home', to: { name: 'home' } }, { title: 'Rooms' }]" />
    <ManageTabs />
    <div class="d-flex flex-wrap align-center ga-2 mb-4">
      <h1 class="text-h4 mr-auto">Rooms</h1>
      <v-btn color="primary" prepend-icon="mdi-plus" data-test="add-room" @click="openAdd">
        Add room
      </v-btn>
    </div>
    <p class="text-medium-emphasis mb-4">
      Each room belongs to a room type. Make a room inactive to stop bookings without deleting it.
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
    <FormAlerts :messages="toggleErrors" />

    <v-skeleton-loader v-if="rooms.isPending.value" type="table-row@5" />

    <template v-else-if="rooms.isError.value">
      <FormAlerts :messages="toFormErrors(rooms.error.value).general" />
      <v-btn variant="tonal" data-test="retry-load" @click="rooms.refetch()">Try again</v-btn>
    </template>

    <v-alert v-else-if="!rooms.data.value.length" type="info" variant="tonal" data-test="empty">
      No rooms yet.
    </v-alert>

    <template v-else>
      <div class="d-flex flex-wrap ga-4 mb-2">
        <v-select
          v-model="typeFilter"
          label="Room type"
          :items="[{ title: 'All room types', value: null }, ...typeChoices]"
          density="compact"
          hide-details
          class="filter"
          data-test="type-filter"
        />
        <v-btn-toggle
          v-model="statusFilter"
          mandatory
          density="compact"
          variant="outlined"
          divided
          aria-label="Show rooms"
          data-test="status-filter"
        >
          <v-btn v-for="filter in STATUS_FILTERS" :key="filter.value" :value="filter.value">
            {{ filter.title }}
          </v-btn>
        </v-btn-toggle>
      </div>

      <p class="text-body-2 text-medium-emphasis mb-2" aria-live="polite" data-test="count">
        Showing {{ shown.length }} of {{ rooms.data.value.length }} rooms
      </p>

      <v-card>
        <v-table>
          <thead>
            <tr>
              <th scope="col">Room</th>
              <th scope="col" class="text-right">Floor</th>
              <th scope="col">Room type</th>
              <th scope="col">Status</th>
              <th scope="col" class="text-right"><span class="d-sr-only">Actions</span></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="room in shown" :key="room.id" data-test="room-row">
              <td>{{ room.number }}</td>
              <td class="text-right">{{ room.floor }}</td>
              <td>{{ room.room_type_name }}</td>
              <td>
                <v-chip
                  size="small"
                  :color="room.is_active ? 'success' : undefined"
                  variant="tonal"
                  label
                >
                  {{ room.is_active ? 'Active' : 'Inactive' }}
                </v-chip>
              </td>
              <td class="text-right text-no-wrap">
                <v-btn
                  variant="text"
                  size="small"
                  :aria-label="`Edit room ${room.number}`"
                  data-test="edit"
                  @click="openEdit(room)"
                >
                  Edit
                </v-btn>
                <v-btn
                  variant="text"
                  size="small"
                  :aria-label="`Block dates for room ${room.number}`"
                  data-test="block-dates"
                  @click="openBlocks(room)"
                >
                  Block dates
                </v-btn>
                <v-btn
                  variant="text"
                  size="small"
                  :disabled="toggle.isPending.value"
                  :aria-label="`${room.is_active ? 'Make inactive' : 'Make active'}: room ${room.number}`"
                  data-test="toggle-active"
                  @click="setActive(room, !room.is_active)"
                >
                  {{ room.is_active ? 'Make inactive' : 'Make active' }}
                </v-btn>
                <v-btn
                  variant="text"
                  size="small"
                  color="error"
                  :aria-label="`Delete room ${room.number}`"
                  data-test="delete"
                  @click="askDelete(room)"
                >
                  Delete
                </v-btn>
              </td>
            </tr>
            <tr v-if="!shown.length">
              <td colspan="5" class="text-medium-emphasis" data-test="no-matches">
                No rooms match these filters.
              </td>
            </tr>
          </tbody>
        </v-table>
      </v-card>
    </template>

    <RoomDialog v-if="editing" :room="editing.room" @close="editing = null" @saved="onSaved" />
    <RoomBlocksDialog v-if="blocking" :room="blocking" @close="blocking = null" />

    <v-dialog :model-value="Boolean(deleting)" max-width="420" @update:model-value="closeDelete">
      <v-card v-if="deleting" data-test="delete-dialog">
        <v-card-title tag="h2">Delete room {{ deleting.number }}?</v-card-title>
        <v-card-text>
          <FormAlerts :messages="deleteErrors" />
          Only a room that has never been booked can be deleted. To stop bookings, make it inactive
          instead.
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

<style scoped>
.filter {
  max-width: 260px;
  min-width: 200px;
}
</style>
