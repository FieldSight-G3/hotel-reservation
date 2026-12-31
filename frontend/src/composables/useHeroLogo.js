/**
 * Whether the home page's large logo is on screen. The top banner leaves its own logo and
 * background out while it is, so the name isn't shown twice.
 * @module composables/useHeroLogo
 */
import { ref } from 'vue'

/** Starts true when the site opens on the home page, so the banner doesn't flash while it loads. */
export const heroLogoVisible = ref(window.location.pathname === import.meta.env.BASE_URL)
