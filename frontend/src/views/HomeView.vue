<script setup>
/**
 * The front page: pick dates and guests, then go straight to the booking
 * page's room step with the stay in the URL. Below that, reasons to stay.
 */
import { useRouter } from 'vue-router'

import HighlightCard from '@/components/HighlightCard.vue'
import StaySearchForm from '@/components/StaySearchForm.vue'
import { draftQuery } from '@/booking/stay'
import { HIGHLIGHTS } from '@/home/highlights'

const router = useRouter()

function search(stay) {
  return router.push({ name: 'booking', query: draftQuery({ ...stay, roomTypeId: null }, 'room') })
}
</script>

<template>
  <div class="home mx-auto">
    <!-- The top bar already shows the hotel's name. -->
    <h1 class="text-title-medium text-medium-emphasis mb-3">Merge work and rest. No conflicts.</h1>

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
.home {
  max-width: 1000px;
}
</style>
