import { describe, expect, it } from 'vitest'

import { ROLES, roleAtLeast } from '@/auth/roles'

describe('roleAtLeast', () => {
  it('ranks Guest < Manager < Admin', () => {
    expect(ROLES).toEqual(['Guest', 'Manager', 'Admin'])
  })

  it.each([
    ['Guest', { Guest: true, Manager: false, Admin: false }],
    ['Manager', { Guest: true, Manager: true, Admin: false }],
    ['Admin', { Guest: true, Manager: true, Admin: true }],
  ])('%s includes the roles below it', (role, expected) => {
    for (const [required, allowed] of Object.entries(expected)) {
      expect(roleAtLeast(role, required)).toBe(allowed)
    }
  })

  it('denies users without a role', () => {
    expect(roleAtLeast(null, 'Guest')).toBe(false)
    expect(roleAtLeast(undefined, 'Guest')).toBe(false)
  })

  it('rejects unknown required roles', () => {
    expect(() => roleAtLeast('Admin', 'Owner')).toThrow('Unknown role')
  })
})
