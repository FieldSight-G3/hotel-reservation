<script setup>
/**
 * The signed-in user's profile: personal info, stay preferences and account.
 *
 * Bookings and saved payment methods get their own tabs when those features land.
 */
import { reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'

import FormAlerts from '@/components/FormAlerts.vue'
import { closeAccount, getMe, updateMe } from '@/api/users'
import { SUPPORT_EMAIL } from '@/config'
import { useSessionStore } from '@/stores/session'
import { toFormErrors } from '@/utils/errors'

const session = useSessionStore()
const router = useRouter()
const queryClient = useQueryClient()

const tab = ref('personal')
const me = useQuery({ queryKey: ['me'], queryFn: getMe, initialData: session.user ?? undefined })

const personal = reactive({ first_name: '', last_name: '', phone: '' })
const preferences = reactive({
  bed_type: 'no_preference',
  floor: 'no_preference',
  smoking: false,
  accessible_room: false,
  marketing_emails: false,
  notes: '',
})

watch(
  () => me.data.value,
  (profile) => {
    if (!profile) return
    Object.assign(personal, {
      first_name: profile.first_name,
      last_name: profile.last_name,
      phone: profile.phone,
    })
    Object.assign(preferences, profile.preferences)
  },
  { immediate: true },
)

const errors = ref({ fields: {}, general: [] })
const saved = ref(false)

const save = useMutation({
  mutationFn: updateMe,
  onMutate: () => {
    errors.value = { fields: {}, general: [] }
    saved.value = false
  },
  onSuccess: (profile) => {
    queryClient.setQueryData(['me'], profile)
    session.setUser(profile)
    saved.value = true
  },
  onError: (error) => {
    errors.value = toFormErrors(error)
  },
})

const confirmClose = ref(false)
const close = useMutation({
  mutationFn: closeAccount,
  onSuccess: async () => {
    queryClient.clear()
    session.setUser(null)
    await router.replace({ name: 'home' })
  },
  onError: (error) => {
    confirmClose.value = false
    errors.value = toFormErrors(error)
  },
})

const bedTypes = [
  { title: 'No preference', value: 'no_preference' },
  { title: 'King', value: 'king' },
  { title: 'Queen', value: 'queen' },
  { title: 'Twin', value: 'twin' },
]
const floors = [
  { title: 'No preference', value: 'no_preference' },
  { title: 'High floor', value: 'high' },
  { title: 'Low floor', value: 'low' },
]

/**
 * Collect field errors for a nested preference key.
 * @param {string} key Preference key.
 * @returns {string[] | undefined} Messages for that key.
 */
function prefError(key) {
  return errors.value.fields[`preferences.${key}`]
}
</script>

<template>
  <div>
    <v-breadcrumbs :items="[{ title: 'Home', to: { name: 'home' } }, { title: 'My profile' }]" />
    <h1 class="text-h4 mb-1">My profile</h1>
    <p v-if="me.data.value" class="text-medium-emphasis mb-4">
      {{ me.data.value.email }} ·
      <v-chip size="small" color="secondary" variant="tonal">{{ me.data.value.role }}</v-chip>
    </p>

    <v-alert v-if="me.isError.value" type="error" variant="tonal" class="mb-4">
      We could not load your profile. Please refresh the page.
    </v-alert>

    <v-card>
      <v-tabs v-model="tab" color="primary" show-arrows>
        <v-tab value="personal">Personal info</v-tab>
        <v-tab value="preferences">Preferences</v-tab>
        <v-tab value="account">Account</v-tab>
      </v-tabs>
      <v-divider />

      <v-card-text>
        <FormAlerts :messages="errors.general" />
        <v-alert
          v-if="saved"
          type="success"
          variant="tonal"
          class="mb-4"
          closable
          @click:close="saved = false"
        >
          Your changes are saved.
        </v-alert>

        <v-window v-model="tab">
          <v-window-item value="personal">
            <v-form @submit.prevent="save.mutate({ ...personal })">
              <v-row>
                <v-col cols="12" sm="6">
                  <v-text-field
                    v-model="personal.first_name"
                    label="First name"
                    autocomplete="given-name"
                    :error-messages="errors.fields.first_name"
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-text-field
                    v-model="personal.last_name"
                    label="Last name"
                    autocomplete="family-name"
                    :error-messages="errors.fields.last_name"
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-text-field
                    v-model="personal.phone"
                    label="Phone"
                    type="tel"
                    autocomplete="tel"
                    hint="For example +1 555 123 4567"
                    :error-messages="errors.fields.phone"
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-text-field
                    :model-value="me.data.value?.email"
                    label="Email"
                    disabled
                    hint="Your sign-in email can't be changed here."
                    persistent-hint
                  />
                </v-col>
              </v-row>
              <v-btn type="submit" color="primary" :loading="save.isPending.value">
                Save personal info
              </v-btn>
            </v-form>
          </v-window-item>

          <v-window-item value="preferences">
            <v-form @submit.prevent="save.mutate({ preferences: { ...preferences } })">
              <v-row>
                <v-col cols="12" sm="6">
                  <v-select
                    v-model="preferences.bed_type"
                    :items="bedTypes"
                    label="Bed type"
                    :error-messages="prefError('bed_type')"
                  />
                </v-col>
                <v-col cols="12" sm="6">
                  <v-select
                    v-model="preferences.floor"
                    :items="floors"
                    label="Floor"
                    :error-messages="prefError('floor')"
                  />
                </v-col>
                <v-col cols="12" sm="4">
                  <v-switch
                    v-model="preferences.accessible_room"
                    label="Accessible room"
                    color="primary"
                  />
                </v-col>
                <v-col cols="12" sm="4">
                  <v-switch v-model="preferences.smoking" label="Smoking room" color="primary" />
                </v-col>
                <v-col cols="12" sm="4">
                  <v-switch
                    v-model="preferences.marketing_emails"
                    label="Offers by email"
                    color="primary"
                  />
                </v-col>
                <v-col cols="12">
                  <v-textarea
                    v-model="preferences.notes"
                    label="Anything else we should know?"
                    counter="500"
                    rows="3"
                    :error-messages="prefError('notes')"
                  />
                </v-col>
              </v-row>
              <v-btn type="submit" color="primary" :loading="save.isPending.value">
                Save preferences
              </v-btn>
            </v-form>
          </v-window-item>

          <v-window-item value="account">
            <h2 class="text-h6 mb-2">Close your account</h2>
            <p class="mb-4 text-medium-emphasis">
              You won't be able to sign in, with your password or GitHub. Your past reservations and
              receipts are kept for the hotel's records. To reopen your account later, email
              <a :href="`mailto:${SUPPORT_EMAIL}`" class="text-primary">{{ SUPPORT_EMAIL }}</a
              >.
            </p>
            <v-btn color="error" variant="outlined" @click="confirmClose = true">
              Close account
            </v-btn>
          </v-window-item>
        </v-window>
      </v-card-text>
    </v-card>

    <v-dialog v-model="confirmClose" max-width="420">
      <v-card>
        <v-card-title>Close your account?</v-card-title>
        <v-card-text>
          You'll be signed out and won't be able to sign in until the hotel reopens your account.
        </v-card-text>
        <v-card-actions>
          <v-spacer />
          <v-btn variant="text" @click="confirmClose = false">Keep my account</v-btn>
          <v-btn color="error" :loading="close.isPending.value" @click="close.mutate()">
            Close account
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </div>
</template>
