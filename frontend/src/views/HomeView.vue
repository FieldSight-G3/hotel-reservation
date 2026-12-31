<script setup>
/**
 * The front page: pick dates and guests, then go straight to the booking
 * page's room step with the stay in the URL. Below that, reasons to stay.
 *
 * The large logo stands in for the banner's, which appears once this one scrolls away.
 */
import { onBeforeUnmount } from 'vue'
import { useRouter } from 'vue-router'

import HighlightCard from '@/components/HighlightCard.vue'
import StaySearchForm from '@/components/StaySearchForm.vue'
import { draftQuery } from '@/booking/stay'
import { heroLogoVisible } from '@/composables/useHeroLogo'
import { HIGHLIGHTS } from '@/home/highlights'

const router = useRouter()

function search(stay) {
  return router.push({ name: 'booking', query: draftQuery({ ...stay, roomTypeId: null }, 'room') })
}

/** Counts the logo as gone once it's under the 64px banner. */
const logoWatch = {
  handler: (isVisible) => (heroLogoVisible.value = isVisible),
  options: { rootMargin: '-64px 0px 0px 0px' },
}
// Before the first check, so the banner doesn't flash when arriving from another page.
heroLogoVisible.value = true
onBeforeUnmount(() => (heroLogoVisible.value = false))
</script>

<template>
  <div class="home mx-auto">
    <div class="text-center pt-4 pb-10">
      <h1
        v-intersect="logoWatch"
        class="hero-logo font-weight-bold text-primary d-inline-flex align-center mt-0 mb-3"
        data-test="hero-logo"
      >
        <v-icon icon="mdi-leaf" size="small" class="mr-1" />
        Willow
      </h1>
      <p class="text-title-medium text-medium-emphasis ma-0">Merge work and rest. No conflicts.</p>
    </div>

    <v-card class="px-4 pt-4" elevation="4" data-test="home-search">
      <StaySearchForm submit-label="Search rooms" @submit="search" />
    </v-card>

    <section class="pt-6" aria-labelledby="highlights-heading">
      <h2 id="highlights-heading" class="text-h5 mb-4">Why stay at Willow</h2>
      <HighlightCard
        v-for="(highlight, index) in HIGHLIGHTS"
        :key="highlight.title"
        :highlight="highlight"
        :reversed="index % 2 === 1"
        class="mb-6"
      />
    </section>
  </div>
</template>

<style scoped>
/* Scales with the screen: about 58px on a small phone, up to 112px. */
.hero-logo {
  font-size: clamp(3rem, 18vw, 7rem);
  line-height: 1;
}
.home {
  max-width: 1000px;
}
</style>
