# Project 2: Hotel Reservation System

| | |
|---|---|
| **Type** | Individual |
| **Timeline** | Four weeks |
| **Where you build** | A public GitHub repository and your own AWS account |
| **Final deliverable** | A working application deployed to AWS with sample data, presented live to the class |

## What We're Looking For

You'll be evaluated on four areas:

1. **Technical architecture and design.** Is the data model sound? Are the Django apps, API endpoints, and Vue components split along sensible lines? Are business rules enforced in the right layer?
2. **User interface and experience.** Can guests, managers, and administrators find what they need and do their job without unnecessary clicks?
3. **Functional and non-functional requirements met.** Does everything in this document work on the deployed site? Is data secure, accurate, and consistent?
4. **Structured development approach.** Did you plan before building, work in small commits and pull requests, and document your decisions?

The section "How You'll Be Evaluated" at the end explains what each area looks like in practice.

## Overview

A hotel wants a web platform for three things:

- letting guests find, book, and pay for rooms;
- letting staff manage rooms, pricing, amenities, and availability;
- giving administrators a clear view of reservations, payments, and occupancy.

A smooth, reliable booking experience matters most to them. A double-booked room or a double-charged card is the worst thing that can happen.

The system has three parts:

- a **Vue 3** frontend;
- a **Django REST Framework** API;
- a **PostgreSQL** database on **Amazon RDS**.

All three must be deployed to AWS.

**The requirements below describe what the hotel needs, not how to build it.** You design the schema, the API, and the screens. Any reasonable design is acceptable **as long as you can justify it.** Expect to be asked "why did you build it this way?" during your presentation.

## Users and Roles

The platform serves three roles: **Guest**, **Hotel Manager**, and **Administrator**.

### Rules that apply to everyone

- Users sign in with **OAuth2 / OpenID Connect** through at least one third-party provider (Google, GitHub, or Facebook), using **django-allauth**.
- Every user gets the access they need **and no more**. Access is enforced by the API on every endpoint. Hiding a button in the UI is not access control.
- Roles are modeled with Django groups and enforced with Django REST Framework permission classes.

| Role | Can do |
|---|---|
| **Guest** | Search rooms; book, modify, and cancel their own reservations; manage their own profile and payment methods |
| **Hotel Manager** | Everything a Guest can, plus create, edit, and delete rooms, room types, pricing, amenities, and availability |
| **Administrator** | Everything a Hotel Manager can, plus view and manage all reservations, transactions, reports, and user roles |

You decide how the Vue client authenticates to the API: tokens (for example, Simple JWT) or secure session cookies. Be ready to explain the trade-offs.

### User Profiles

Users must be able to view and update:

- their personal information;
- their saved bookings;
- their stored payment methods;
- their preferences.

## Room Management

Hotel Managers must be able to:

- add, edit, and delete rooms and room types;
- set nightly pricing, amenities, and availability;
- see their changes reflected on guest-facing pages right away, without a redeploy.

Every room has a **maximum guest capacity**. The system must enforce it in the API and in the database, not only in the form.

## Reservation Management

### Booking

When a guest books a room, they must be able to:

- choose check-in and check-out dates, a room type, and the number of guests;
- see current availability for those dates throughout the booking flow;
- receive a confirmation email once the booking is paid (Amazon SES or another provider).

The system must validate availability and capacity before confirming, and must **never double-book a room**.

### After Booking

Guests must be able to:

- see their upcoming and past reservations;
- cancel within the hotel's cancellation policy;
- modify a reservation (change dates or room type) when the new selection is available, with any price difference charged or refunded.

### Administration

Administrators need a dashboard to search, filter, sort, and manage every reservation, for example by guest, date range, room, or status.

## Payment Processing

Use the **Stripe API in test mode**. A simulated payment service is acceptable only with instructor approval. If you use one, it must still produce transaction IDs and status changes, and it must sit behind the same service interface so Stripe could replace it later.

The payment system has to meet these requirements:

- **Payments go through Stripe Payment Intents.** Support cards and at least one digital wallet.
- **Statuses stay current.** Stripe webhooks update payment status on the server.
- **Refunds and receipts work.** Cancellations and downward modifications issue refunds; every payment produces a receipt.
- **Card data never touches your system.** Store only Stripe customer and payment-method IDs. Card numbers and CVCs must never reach your server or database.
- **Administrators can see the money.** They can view transaction history and payment statuses, and export financial reports (CSV at minimum).
- **Occupancy is reported.** Generate reports on room occupancy and revenue over time (by day, week, and month), showing trends in utilization.

## Edge Cases

These are the requirements most likely to break in a demo. Handle each one deliberately.

- **Overbooking.** Two guests try to book the same room for overlapping dates at the same moment. Only one booking may succeed. Enforce this in the database, not only in Python. Include an automated test that proves concurrent requests cannot both succeed.
- **Payment failures.** The guest sees a clear message and can retry. The reservation is held for a short time while they retry, and the hold is released automatically if payment never succeeds. A double-click must not charge twice.
- **Session expiration.** Users are warned before their session or token expires during booking. The in-progress reservation is preserved so nothing is lost when they sign in again.

## User Interface and Experience

- **Responsive design.** Every page works on desktop, tablet, and mobile widths.
- **Intuitive navigation.** Sections and buttons are clearly labeled. Use breadcrumbs, collapsible menus, and tabs where they help. Vue Router route guards keep users out of pages their role can't use.
- **Search and filter.** Guests can filter rooms by dates, guest count, price, room type, and amenities. Filters appear in the URL so results can be bookmarked and shared.
- **Friendly errors.** The API returns consistent, structured errors. The client turns them into clear messages (room no longer available, invalid payment details, validation errors), never raw stack traces.

## Code Quality and Maintainability

These are non-functional requirements, and they count as much as the features above.

- **Data is validated where mistakes are likely.** Examples: check-out after check-in, guest counts within capacity, prices and refunds that can't be negative.
- **Business rules live in the right place.** Logic belongs in services or model methods, not in views or Vue components. Rules that protect data integrity are backed by database constraints.
- **Code is documented.** Python docstrings (Google or NumPy style) on modules, classes, and public functions; JSDoc on composables, stores, and utilities. The API has an OpenAPI schema.
- **Code follows industry practice.** SOLID and DRY principles. Python passes Ruff (or Black plus Flake8); JavaScript passes ESLint and Prettier.
- **Nothing secret is committed.** Database credentials, the Django secret key, OAuth secrets, and Stripe keys live in AWS Secrets Manager or SSM Parameter Store, never in the repository.
- **The UI looks professional.** Use a component library (Vuetify, PrimeVue, or Quasar) or an equivalent design system of your own, applied consistently.

## Technical Requirements

| Layer | Required |
|---|---|
| **Backend** | Python 3.12+, Django 5.2 LTS, Django REST Framework |
| **Authentication** | django-allauth with at least one OAuth2 / OpenID Connect provider |
| **Database** | PostgreSQL on Amazon RDS, schema managed only through Django migrations |
| **Frontend** | Vue 3 (Composition API) with Vite and Vue Router |
| **Client state** | Pinia |
| **Server data** | TanStack Query for Vue (or Pinia Colada) for caching, refetching, and invalidating API data |
| **Payments** | Stripe API in test mode |
| **Testing** | pytest-django for the API, Vitest for the client | 

### AWS Deployment

- **Frontend:** the built Vue app served from Amazon S3 behind Amazon CloudFront.
- **Backend:** the Django API on AWS Elastic Beanstalk or Amazon ECS on Fargate, behind a load balancer with HTTPS.
- **Database:** Amazon RDS for PostgreSQL in a private subnet, reachable only from the backend.
- **Email:** Amazon SES (sandbox mode is fine).

## What "Done" Looks Like

When you present, you should have all of the following:

- A public GitHub repository with a README covering setup, architecture, environment variables, and the live URL.
- The application deployed and working on AWS.
- A data model that supports everything in this document. You should be able to show an entity-relationship diagram and explain it.
- An architecture diagram of your AWS deployment.
- OpenAPI documentation for the API.
- Full create, read, update, and delete functionality for rooms, room types, amenities, reservations, and user profiles.
- Passing test suites for the backend and frontend, including the concurrent-booking test.
- Enough sample data for the reports to mean something: at least **3 room types, 20 rooms, 10 guest accounts, 30 reservations (a mix of past, upcoming, and cancelled), and 15 payments** including at least one refund and one failed payment.

## How You'll Be Evaluated

| Area | What strong work looks like |
|---|---|
| **Technical architecture and design** | Every model and relationship has a clear purpose. Django apps have focused responsibilities. Business rules are enforced in the database and API, not just the UI. You can justify each choice. |
| **User interface and experience** | Each role has a clean place to work. Guests can find, book, and pay for a room without help. Errors are clear and recoverable. The UI works on every screen size. |
| **Functional and non-functional requirements** | Every requirement in this document works on the deployed site. Access is correct for each role tested. Concurrent bookings and failed payments are handled. Code is documented, linted, and tested. |
| **Structured development approach** | There is evidence that you planned before building, such as a backlog, a schema sketch, or a list of design decisions. Work arrives in small commits and pull requests. You can explain the trade-offs you considered. |

## Features Worth Considering

You don't have to use all of these, and you may use tools not listed. Pick the right tool for each requirement.

- Django model constraints, including `CheckConstraint`, `UniqueConstraint`, and PostgreSQL `ExclusionConstraint`
- `transaction.atomic()` and `select_for_update()`
- Django REST Framework viewsets, serializers, and permission classes
- django-filter for search and filtering
- drf-spectacular for OpenAPI and Swagger UI
- Idempotency keys on payment requests
- A scheduled job (Celery beat, or a management command run by Amazon EventBridge) to release expired holds
- Stripe Payment Element, webhooks, and the Stripe CLI for local webhook testing
- Vue Router navigation guards and Pinia stores
- TanStack Query query invalidation after mutations
- GitHub Actions for tests, linting, and deployment

## Presentation

You'll present your application live at the end of the project. Your instructor will confirm the time limit. Plan to:

- walk through your data model and architecture and explain your key design decisions;
- demonstrate a guest searching, booking, paying, and receiving a confirmation;
- demonstrate a modification and a cancellation, with the refund visible in Stripe;
- show a failed payment and a successful retry;
- show that two simultaneous bookings for the same room cannot both succeed;
- prove your access rules by working as at least two different roles;
- show the administrator's reservation dashboard and reports;
- answer questions about why you built things the way you did.
