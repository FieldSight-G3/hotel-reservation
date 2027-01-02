<script setup>
/** Moves between the Manage screens (#10). Each tab is a link, so the address stays shareable. */
const TABS = [
  { title: 'Rooms', to: { name: 'manage-rooms' } },
  { title: 'Room types', to: { name: 'manage-room-types' } },
  { title: 'Amenities', to: { name: 'manage-amenities' } },
]
</script>

<template>
  <nav aria-label="Manage">
    <v-tabs color="primary" class="mb-4" data-test="manage-tabs">
      <v-tab v-for="tab in TABS" :key="tab.title" :to="tab.to">{{ tab.title }}</v-tab>
    </v-tabs>
  </nav>
</template>
