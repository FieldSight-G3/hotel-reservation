<script setup>
import { differenceLabel, formatMoney, plural } from '@/utils/format'

defineProps({
  option: { type: Object, required: true },
  isCurrent: { type: Boolean, default: false },
  canChoose: { type: Boolean, default: true },
})
const emit = defineEmits(['choose'])
</script>

<template>
  <article class="room-option" :class="{ unavailable: !option.available }">
    <header>
      <h3>{{ option.room_type_name }}</h3>
      <span v-if="isCurrent" class="current">Current room</span>
    </header>
    <p>Up to {{ plural(option.max_guests, 'guest') }}</p>
    <p v-if="!option.available" class="not-available">Not available for these dates</p>
    <template v-else>
      <p class="total">New total {{ formatMoney(option.new_total) }}</p>
      <p class="difference">{{ differenceLabel(option.difference) }}</p>
      <button v-if="canChoose" type="button" @click="emit('choose')">
        Choose {{ option.room_type_name }}
      </button>
    </template>
  </article>
</template>

<style scoped>
.room-option {
  border: 1px solid #d0d5dd;
  border-radius: 8px;
  padding: 1rem;
}
.room-option header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 1rem;
}
.room-option h3 {
  margin: 0;
  font-size: 1rem;
}
.unavailable {
  opacity: 0.6;
}
.current {
  font-size: 0.85rem;
  padding: 0.15rem 0.5rem;
  border-radius: 999px;
  background: rgb(var(--v-theme-surface-variant));
  color: rgb(var(--v-theme-on-surface-variant));
}
.total,
.difference {
  font-weight: 600;
}
</style>
