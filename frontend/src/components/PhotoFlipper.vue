<script setup>
/**
 * One photo at a time, with buttons to flip through the rest. Shows an icon when there are no
 * photos, or in place of one that fails to load. A parent can fade the buttons with the
 * `--flip-opacity` CSS variable; they're always solid when hovered or focused.
 */
import { computed, reactive, ref } from 'vue'

const props = defineProps({
  /** Photos in order, each `{url, alt}`. */
  photos: { type: Array, default: () => [] },
  /** What the photos show, such as "Gym". Names the buttons for screen readers. */
  name: { type: String, required: true },
  /** Icon to show without a photo. */
  icon: { type: String, default: 'mdi-image-outline' },
})

const index = ref(0)
const failed = reactive(new Set())

/** Back to the first photo if the list got shorter. */
const position = computed(() => (index.value < props.photos.length ? index.value : 0))
const photo = computed(() => props.photos[position.value])

function flip(step) {
  const count = props.photos.length
  index.value = (position.value + step + count) % count
}
</script>

<template>
  <div class="flipper">
    <img
      v-if="photo && !failed.has(photo.url)"
      :key="photo.url"
      :src="photo.url"
      :alt="photo.alt"
      class="photo d-block"
      loading="lazy"
      @error="failed.add(photo.url)"
    />
    <v-sheet
      v-else
      class="photo d-flex align-center justify-center"
      color="surface-variant"
      data-test="photo-placeholder"
    >
      <v-icon :icon="icon" size="56" />
    </v-sheet>

    <template v-if="photos.length > 1">
      <v-btn
        :aria-label="`Previous photo of ${name}`"
        icon="mdi-chevron-left"
        size="small"
        class="previous"
        data-test="previous-photo"
        @click="flip(-1)"
      />
      <v-btn
        :aria-label="`Next photo of ${name}`"
        icon="mdi-chevron-right"
        size="small"
        class="next"
        data-test="next-photo"
        @click="flip(1)"
      />
      <span class="position text-caption" role="status" data-test="photo-position">
        {{ position + 1 }} of {{ photos.length }}
      </span>
    </template>
  </div>
</template>

<style scoped>
.flipper {
  position: relative;
}
.photo {
  width: 100%;
  aspect-ratio: 4 / 3;
  object-fit: cover;
}
.previous,
.next {
  position: absolute;
  top: 50%;
  transform: translateY(-50%);
  opacity: var(--flip-opacity, 1);
  transition: opacity 0.2s;
}
.previous:hover,
.next:hover,
.previous:focus-visible,
.next:focus-visible {
  opacity: 1;
}
.previous {
  left: 8px;
}
.next {
  right: 8px;
}
.position {
  position: absolute;
  bottom: 8px;
  left: 50%;
  transform: translateX(-50%);
  padding: 0 8px;
  border-radius: 8px;
  color: #fff;
  background: rgb(0 0 0 / 65%);
}
</style>
