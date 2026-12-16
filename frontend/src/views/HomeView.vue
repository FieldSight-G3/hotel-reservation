<script setup>
/**
 * The front page: pick dates and guests, then go straight to the booking
 * page's room step with the stay in the URL.
 */
import { useRouter } from 'vue-router'

import StaySearchForm from '@/components/StaySearchForm.vue'
import { draftQuery } from '@/booking/stay'

const router = useRouter()

function search(stay) {
  return router.push({ name: 'booking', query: draftQuery({ ...stay, roomTypeId: null }, 'room') })
}
</script>

<template>
  <div class="home mx-auto">
    <section class="text-center py-8" aria-labelledby="home-heading">
      <h1 id="home-heading" class="text-h3 mb-2">Willow</h1>
      <p class="text-h6 text-medium-emphasis">Quiet rooms under the willows. Find yours.</p>
    </section>

    <v-card class="pa-2" elevation="4" data-test="home-search">
      <v-card-title as="h2" class="text-h6">When are you staying?</v-card-title>
      <v-card-text>
        <StaySearchForm submit-label="Search rooms" @submit="search" />
      </v-card-text>
    </v-card>
  </div>
</template>

<style scoped>
.home {
  max-width: 1000px;
}
</style>
