<template>
  <v-row justify="center">
    <v-col cols="12" sm="8" md="6">
      <v-card class="pa-6 text-center">
        <h1 class="text-h5 mb-2">Page not found</h1>
        <p class="mb-6 text-medium-emphasis">That page doesn't exist or has moved.</p>
        <v-btn color="primary" :to="{ name: 'home' }">Go to the home page</v-btn>
      </v-card>
    </v-col>
  </v-row>
</template>
