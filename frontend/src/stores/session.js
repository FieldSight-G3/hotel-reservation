/**
 * Who is signed in, and what they may see.
 *
 * Holds the signed-in user's profile (with role), the social providers the
 * API offers, and any pending sign-in step. Server data other than the
 * session itself belongs in TanStack Query, not here.
 * @module stores/session
 */
import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

import * as authApi from '@/api/auth'
import { getMe } from '@/api/users'
import { roleAtLeast } from '@/auth/roles'

export const useSessionStore = defineStore('session', () => {
  /** @type {import('vue').Ref<import('@/api/users').Profile | null>} */
  const user = ref(null)
  /** @type {import('vue').Ref<Array<{id: string, name: string}>>} */
  const providers = ref([])
  /** @type {import('vue').Ref<Array<object>>} */
  const flows = ref([])
  const ready = ref(false)
  let initPromise = null

  const isAuthenticated = computed(() => user.value !== null)
  const role = computed(() => user.value?.role ?? null)
  const pendingProviderSignup = computed(
    () => flows.value.find((flow) => flow.id === 'provider_signup' && flow.is_pending) ?? null,
  )

  /**
   * Store an allauth state and load the profile when signed in.
   * @param {import('@/api/auth').AuthState} state The state from the API.
   * @returns {Promise<void>}
   */
  async function applyAuthState(state) {
    flows.value = state.flows
    user.value = state.isAuthenticated ? await getMe() : null
  }

  /**
   * Load providers and the current session from the API.
   * @returns {Promise<void>}
   */
  async function refresh() {
    try {
      const [config, state] = await Promise.all([authApi.getConfig(), authApi.getSession()])
      providers.value = config.providers
      await applyAuthState(state)
    } catch {
      // API unreachable: behave as signed out; pages show their own errors.
      user.value = null
    } finally {
      ready.value = true
    }
  }

  /**
   * Load the session once. Route guards await this before the first navigation.
   * @returns {Promise<void>}
   */
  function init() {
    initPromise ??= refresh()
    return initPromise
  }

  /**
   * Sign in with email and password.
   * @param {{email: string, password: string}} credentials Form values.
   * @returns {Promise<void>}
   */
  async function login(credentials) {
    await applyAuthState(await authApi.login(credentials))
  }

  /**
   * Create an account and sign in.
   * @param {{email: string, password: string}} details Form values.
   * @returns {Promise<void>}
   */
  async function signup(details) {
    await applyAuthState(await authApi.signup(details))
  }

  /**
   * Finish a GitHub sign-in that is waiting for an email address.
   * @param {{email: string}} details Form values.
   * @returns {Promise<void>}
   */
  async function completeProviderSignup(details) {
    await applyAuthState(await authApi.providerSignup(details))
  }

  /**
   * Leave for an OAuth provider; the browser comes back to `/auth/callback`.
   * @param {string} provider Provider id, for example `"github"`.
   * @param {string} [next] App path to land on afterwards.
   */
  function loginWithProvider(provider, next = '/') {
    authApi.redirectToProvider(provider, `/auth/callback?next=${encodeURIComponent(next)}`)
  }

  /**
   * Sign out and forget the user.
   * @returns {Promise<void>}
   */
  async function logout() {
    try {
      await authApi.logout()
    } finally {
      user.value = null
      flows.value = []
    }
  }

  /**
   * Replace the cached profile after an update.
   * @param {import('@/api/users').Profile | null} profile The new profile.
   */
  function setUser(profile) {
    user.value = profile
  }

  /**
   * Tell whether the user's role is `required` or higher. Superusers arrive as Admin.
   * @param {string} required Minimum role.
   * @returns {boolean} Whether the user qualifies.
   */
  function hasRole(required) {
    return roleAtLeast(role.value, required)
  }

  return {
    user,
    providers,
    flows,
    ready,
    isAuthenticated,
    role,
    pendingProviderSignup,
    init,
    refresh,
    login,
    signup,
    completeProviderSignup,
    loginWithProvider,
    logout,
    setUser,
    hasRole,
  }
})
