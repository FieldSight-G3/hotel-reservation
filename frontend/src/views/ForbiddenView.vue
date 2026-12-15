<template>
  <v-row justify="center">
    <v-col cols="12" sm="8" md="6">
      <v-card class="pa-6 text-center">
        <v-icon icon="mdi-lock-outline" size="48" color="primary" class="mb-4" />
        <h1 class="text-h5 mb-2">You don't have access to this page</h1>
        <p class="mb-6 text-medium-emphasis">
          Your account's role doesn't include this area. If you think it should, ask a hotel
          administrator.
        </p>
        <v-btn color="primary" :to="{ name: 'home' }">Go to the home page</v-btn>
      </v-card>
    </v-col>
  </v-row>
</template>
