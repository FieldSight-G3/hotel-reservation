<script setup>
/**
 * One reason to stay on the home page: photos to flip through beside a title and a line. The two
 * stack on a phone. The flip buttons stay out of the way until the card is hovered.
 */
import PhotoFlipper from '@/components/PhotoFlipper.vue'

defineProps({
  /** A highlight from `@/home/highlights`. */
  highlight: { type: Object, required: true },
  /** Put the photos on the right, so a list of cards alternates. */
  reversed: { type: Boolean, default: false },
})
</script>

<template>
  <v-card class="highlight" :class="{ reversed }" data-test="highlight" tag="article">
    <PhotoFlipper
      class="photos"
      :photos="highlight.photos"
      :name="highlight.title"
      :icon="highlight.icon"
    />
    <div class="pa-6 align-self-center">
      <h3 class="text-h5 mb-2">{{ highlight.title }}</h3>
      <p class="text-body-1 text-medium-emphasis">{{ highlight.line }}</p>
    </div>
  </v-card>
</template>

<style scoped>
@media (min-width: 600px) {
  .highlight {
    display: grid;
    grid-template-columns: 1fr 1fr;
  }
  .reversed .photos {
    order: 1;
  }
}
/* Touch screens have no hover, so the buttons always show there. */
@media (hover: hover) {
  .highlight {
    --flip-opacity: 0;
  }
  .highlight:hover {
    --flip-opacity: 0.6;
  }
}
</style>
