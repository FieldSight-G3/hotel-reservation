# Backlog

A starting backlog drawn from the project brief. Split it into GitHub issues and
assign them. Each item should land as one or more small PRs. Order is a
suggestion: earlier epics unblock later ones.

## Epic 0: Foundations (done in the scaffold)

- [x] Django 5.2 + DRF project, Postgres via docker-compose, health check, OpenAPI at `/api/docs/`
- [x] Vue 3 + Vite + Router + Pinia + TanStack Query, API client, Vitest
- [ ] GitHub Actions: Ruff + pytest (with a Postgres service), ESLint + Prettier + Vitest
- [ ] Consistent API error format (custom DRF exception handler), mapped to friendly client messages
- [ ] Pick a component library (Vuetify / PrimeVue / Quasar) and set up the app shell (nav, breadcrumbs, responsive layout)

## Epic 1: Accounts and roles

- [ ] django-allauth with Google and/or GitHub OAuth (headless mode for the SPA)
- [ ] Groups `Guest`, `Manager`, `Admin` created by a data migration; new users join `Guest`
- [ ] DRF permission classes (`IsManager`, `IsAdmin`, `IsOwnerOrAdmin`) on every endpoint
- [ ] Profile API and page: personal info, preferences
- [ ] Vue Router guards by role; Pinia `session` store (current user, roles)
- [ ] Session-expiry warning during booking; in-progress booking kept in local storage and restored after sign-in

## Epic 2: Rooms (Manager)

- [ ] Models: `RoomType`, `Room`, `Amenity`, rate/pricing, availability blocks
- [ ] DB constraints: capacity > 0, price ≥ 0, unique room number
- [ ] CRUD API + manager screens for rooms, room types, amenities, pricing, availability

## Epic 3: Search and booking (Guest)

- [ ] Availability search: dates, guests, price, room type, amenities (django-filter); filters kept in the URL query
- [ ] Reservation model with the PostgreSQL exclusion constraint (no overlapping active stays per room)
- [ ] Booking service: validate dates and capacity, create a time-limited **hold**
- [ ] Automated concurrency test: two simultaneous bookings, exactly one succeeds
- [ ] Release expired holds (management command run on a schedule)
- [ ] My reservations: upcoming and past, cancel within policy, modify dates or room type

## Epic 4: Payments (Stripe test mode)

- [ ] Stripe customer per user; saved payment methods (IDs only, never card data)
- [ ] PaymentIntent per hold with an idempotency key (no double charge on double click)
- [ ] Payment Element in Vue (cards + one wallet); clear failure message and retry
- [ ] Webhook endpoint (signature verified) updates payment and reservation status
- [ ] Refunds on cancellation and downward modification; extra charge on upward modification
- [ ] Receipts; confirmation email via SES once paid

## Epic 5: Admin dashboard and reports

- [ ] Reservation dashboard: search, filter, sort, manage (guest, date range, room, status)
- [ ] Transaction history and payment statuses; CSV export
- [ ] Occupancy and revenue reports by day / week / month
- [ ] Manage user roles

## Epic 6: Deployment and demo

- [ ] Secrets in Secrets Manager / SSM (DB, Django key, OAuth, Stripe)
- [ ] RDS Postgres in a private subnet; API on Elastic Beanstalk or ECS Fargate behind HTTPS ALB
- [ ] Frontend on S3 + CloudFront; SES (sandbox) verified sender
- [ ] Seed command: ≥3 room types, 20 rooms, 10 guests, 30 reservations, 15 payments (incl. a refund and a failed payment)
- [ ] README: setup, architecture diagram, ERD, env vars, live URL

## Decisions to make early (write them down in `docs/decisions.md`)

- Session cookies vs JWT for the SPA. The scaffold assumes session cookies + CSRF, which is simplest with allauth and the dev proxy.
- Elastic Beanstalk vs ECS Fargate.
- How expired holds are released: scheduled command (EventBridge) vs check on read, or both.
- Cancellation policy (for example, a full refund up to 48 hours before check-in).
