/**
 * Route guards based on sign-in state and role.
 *
 * Route meta:
 * - `requiresAuth: true`: must be signed in.
 * - `role: 'Manager'`: must hold that role or a higher one (implies `requiresAuth`).
 * - `guestOnly: true`: pages such as login that signed-in users skip.
 *
 * Guards only keep people out of screens they cannot use. The API enforces
 * access on every endpoint regardless.
 * @module router/guards
 */

/**
 * Build the global `beforeEach` guard.
 * @param {() => ReturnType<typeof import('@/stores/session').useSessionStore>} getSession
 *   Returns the session store (called lazily, after Pinia is installed).
 * @returns {import('vue-router').NavigationGuardWithThis<undefined>} The guard.
 */
export function createAuthGuard(getSession) {
  return async (to) => {
    const session = getSession()
    await session.init()

    const role = to.meta.role
    const requiresAuth = Boolean(to.meta.requiresAuth || role)

    if (to.meta.guestOnly && session.isAuthenticated) {
      return { name: 'profile' }
    }
    if (requiresAuth && !session.isAuthenticated) {
      return { name: 'login', query: { next: to.fullPath } }
    }
    if (role && !session.hasRole(role)) {
      return { name: 'forbidden' }
    }
    return true
  }
}
