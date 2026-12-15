# Request for Proposal: Hotel Reservation Platform

[Issue date] · [Issuer contact]

> **Status of this draft.** Requirements are filled in from the Hotel Reservation System project document. Items in `[brackets]` need your input. Some are missing from that document (issuer, solicitation number, dates, page limits). Others are default values I proposed where the document was vague: hold length, session-warning lead time, catalog refresh time, and the cancellation-policy rule. Admin reservation actions (RES-9) are my reading of "manage" in the document. Attachment A is filled in as a planned design; its Status, Evidence and test-count fields are blank.

---

## 1. Solicitation summary

| Item | Detail |
|---|---|
| Solicitation no. | [XX-RFP-YYYY-NNN-01] |
| Issuing organization | [Client name] ("the Client") |
| Offeror | [Who is responding] ("the Offeror") |
| Procurement type | Build-and-demonstrate project |
| Submission model | Individual. One named person per submission. |
| Period of performance | Four weeks from issue date |
| Build environment | Offeror-owned public GitHub repository and Offeror-owned AWS account |
| Required submissions | (1) Technical proposal per Attachment A; (2) working application deployed to AWS with sample data; (3) live presentation and demonstration |

The requirements in Sections 3–5 describe **what the Hotel needs, not how to build it.** The Offeror designs the schema, the API and the screens. Any reasonable design is acceptable if the Offeror can justify it. Evaluators will ask "why did you build it this way?" during the presentation.

## 2. Background and objectives

A hotel wants a web platform that makes booking smooth and reliable. Its top priority is a smooth, reliable booking experience.

**Worst outcomes.** A double-booked room or a double-charged card is the worst thing that can happen. Proposals will be judged heavily on how they prevent both.

The solution serves three objectives:

1. Let guests find, book and pay for rooms.
2. Let staff manage rooms, pricing, amenities and availability.
3. Give administrators a clear view of reservations, payments and occupancy.

The solution has three parts, all deployed to AWS:

- a **Vue 3** frontend;
- a **Django REST Framework** API;
- a **PostgreSQL** database on **Amazon RDS**.

**Defined terms.** These terms have one meaning throughout this RFP and every proposal.

| Term | Meaning |
|---|---|
| Hold | A temporary claim on a room for specific dates while payment is pending. A hold blocks other guests from booking those dates. |
| Active reservation | A reservation that is held or confirmed. Cancelled and expired reservations are not active. |
| Confirmed | A reservation whose payment has succeeded. |
| Guest | A user in the Guest role. A guest can also be a Hotel Manager or Administrator acting as a guest. |

## 3. Functional requirements

Each requirement carries an ID. Where a requirement has parts, each part has its own ID (for example, EDGE-2a). Citing a parent ID such as EDGE-2 covers all its parts. The compliance matrix (Attachment A, Section A.2) must map every ID, including parts, to a proposal section and to evidence.

### 3.1 Users, roles and access

| ID | Requirement |
|---|---|
| AUTH-1 | Users shall sign in with OAuth2 / OpenID Connect through at least one third-party provider (Google, GitHub or Facebook), using django-allauth. |
| AUTH-2 | Every user shall receive the access they need and no more. The API shall enforce access on every endpoint. Hiding a button in the UI is not access control. |
| AUTH-3 | Roles shall be modeled with Django groups and enforced with Django REST Framework permission classes. |
| AUTH-4 | The platform shall support three roles (Guest, Hotel Manager, Administrator) with the permissions in the role table below. |
| AUTH-5 | The Offeror shall choose how the Vue client authenticates to the API (tokens such as Simple JWT, or secure session cookies) and explain the trade-offs. |
| AUTH-6 | Administrators shall view users and assign or remove the Guest, Hotel Manager and Administrator roles. Guests and Hotel Managers shall not be able to reach this function. |

| Role | Permissions |
|---|---|
| Guest | Search rooms; book, modify and cancel own reservations; manage own profile and payment methods |
| Hotel Manager | Everything a Guest can, plus create, edit and delete rooms, room types, pricing, amenities and availability |
| Administrator | Everything a Hotel Manager can, plus view and manage all reservations, transactions, reports and user roles |

### 3.2 User profiles

| ID | Requirement |
|---|---|
| PROF-1a | Users shall view and update their personal information. |
| PROF-1b | Users shall view their saved bookings. |
| PROF-1c | Users shall view and manage their stored payment methods, as Stripe references only (see PAY-5). |
| PROF-1d | Users shall view and update their preferences. |

### 3.3 Room management

| ID | Requirement |
|---|---|
| ROOM-1 | Hotel Managers shall add, edit and delete rooms and room types. |
| ROOM-2a | Hotel Managers shall set nightly pricing for rooms or room types. The Offeror shall state the pricing model chosen (for example, one rate per room type, or rates by date) in A.3. |
| ROOM-2b | Hotel Managers shall create, edit and delete amenities and assign them to rooms or room types. |
| ROOM-2c | Hotel Managers shall set room availability, for example by blocking a room for maintenance. |
| ROOM-3 | A manager's change shall appear on guest-facing pages within [30] seconds of saving, without a redeploy. |
| ROOM-4 | Every room shall have a maximum guest capacity. The system shall enforce it in the API and in the database, not only in the form. |

### 3.4 Reservation management

| ID | Requirement |
|---|---|
| RES-1a | Guests shall choose check-in and check-out dates. |
| RES-1b | Guests shall choose a room type. |
| RES-1c | Guests shall enter the number of guests. |
| RES-2 | Guests shall see current availability for those dates throughout the booking flow. |
| RES-3 | Guests shall receive a confirmation email once the booking is paid (Amazon SES or another provider). |
| RES-4 | The system shall validate availability and capacity before confirming and shall never double-book a room. |
| RES-5 | Guests shall see their upcoming and past reservations. |
| RES-6 | Guests shall cancel their own reservations within the hotel's cancellation policy. The Offeror shall define the policy in A.3 with at least one time-before-check-in rule that changes the refund amount, and the API shall enforce it. |
| RES-7a | Guests shall modify a reservation (change dates or room type) only when the new selection is available. |
| RES-7b | The system shall charge or refund any price difference caused by a modification. |
| RES-8 | Administrators shall have a dashboard to search, filter, sort and view every reservation, for example by guest, date range, room or status. |
| RES-9 | Administrators shall manage any reservation from the dashboard: cancel it, or change its dates or room type. Charges and refunds follow RES-7b and PAY-4a. |

### 3.5 Payment processing

| ID | Requirement |
|---|---|
| PAY-1 | Payments shall use the Stripe API in test mode. A simulated payment service is acceptable only with written Client approval. If used, it shall produce transaction IDs and status changes and sit behind the same service interface so Stripe could replace it later. |
| PAY-2a | Payments shall go through Stripe Payment Intents. |
| PAY-2b | Payments shall support cards and at least one digital wallet (such as Apple Pay or Google Pay), working in Stripe test mode. |
| PAY-3 | Stripe webhooks shall update payment status on the server. |
| PAY-4a | Cancellations and downward modifications shall issue refunds through Stripe. |
| PAY-4b | Every payment shall produce a receipt the guest can open in the app or receive by email. |
| PAY-5 | Card data shall never touch the Offeror's system. Only Stripe customer and payment-method IDs may be stored. Card numbers and CVCs shall never reach the server or database. |
| PAY-6a | Administrators shall view transaction history and payment statuses. |
| PAY-6b | Administrators shall export financial reports as CSV at minimum. The Offeror shall state the columns in the proposal. |
| PAY-7 | The system shall report room occupancy and revenue over time (by day, week and month), showing trends in utilization. |

## 4. Edge-case and user experience requirements

### 4.1 Edge cases

These are the requirements most likely to break in a demo. The proposal must describe a deliberate design for each, and the demonstration must show each one working.

| ID | Requirement |
|---|---|
| EDGE-1a | **Overbooking.** When two guests try to book the same room for overlapping dates at the same moment, only one booking shall succeed. |
| EDGE-1b | The database shall enforce EDGE-1a, not only Python code. |
| EDGE-1c | An automated test shall prove that concurrent requests cannot both succeed. |
| EDGE-2a | **Payment failures.** When a payment fails, the guest shall see a clear message that says what went wrong. |
| EDGE-2b | The guest shall be able to retry the payment without restarting the booking. |
| EDGE-2c | The reservation shall be held for [15] minutes from the start of checkout while the guest retries. |
| EDGE-2d | The system shall release the hold automatically, within [2] minutes after it expires, if payment never succeeds. |
| EDGE-2e | A double-click or repeated submit shall not charge the guest twice. |
| EDGE-3a | **Session expiration.** The system shall warn users at least [5] minutes before their session or token expires during booking. |
| EDGE-3b | The in-progress reservation shall be preserved so nothing is lost when the user signs in again. |

### 4.2 User interface and experience

| ID | Requirement |
|---|---|
| UX-1 | Every page shall work at desktop, tablet and mobile widths. |
| UX-2 | Sections and buttons shall be clearly labeled, using breadcrumbs, collapsible menus and tabs where they help. Vue Router route guards shall keep users out of pages their role cannot use. |
| UX-3 | Guests shall filter rooms by dates, guest count, price, room type and amenities. Filters shall appear in the URL so results can be bookmarked and shared. |
| UX-4 | The API shall return consistent, structured errors. The client shall turn them into clear messages (room no longer available, invalid payment details, validation errors), never raw stack traces. |
| UX-5 | The UI shall use a component library (Vuetify, PrimeVue or Quasar) or an equivalent design system of the Offeror's own, applied consistently. |

Guests, managers and administrators should each find what they need and do their job without unnecessary clicks. A guest should be able to find, book and pay for a room without help.

## 5. Non-functional, technical and deployment requirements

Non-functional requirements count as much as the features in Sections 3–4.

### 5.1 Code quality and maintainability

| ID | Requirement |
|---|---|
| NFR-1 | Data shall be validated where mistakes are likely. Examples: check-out after check-in, guest counts within capacity, prices and refunds that cannot be negative. |
| NFR-2 | Business rules shall live in services or model methods, not in views or Vue components. Rules that protect data integrity shall be backed by database constraints. |
| NFR-3 | Python modules, classes and public functions shall have docstrings (Google or NumPy style). Composables, stores and utilities shall have JSDoc. The API shall have an OpenAPI schema. |
| NFR-4 | Code shall follow SOLID and DRY principles. Python shall pass Ruff (or Black plus Flake8). JavaScript shall pass ESLint and Prettier. |
| NFR-5 | No secret shall be committed. Database credentials, the Django secret key, OAuth secrets and Stripe keys shall live in AWS Secrets Manager or SSM Parameter Store, never in the repository. |
| NFR-6 | Development shall follow a structured approach: planning before building (backlog, schema sketch, design decisions), small commits and pull requests, and documented trade-offs. |

### 5.2 Required technology stack

| ID | Layer | Required |
|---|---|---|
| TECH-1 | Backend | Python 3.12+, Django 5.2 LTS, Django REST Framework |
| TECH-2 | Authentication | django-allauth with at least one OAuth2 / OpenID Connect provider |
| TECH-3 | Database | PostgreSQL on Amazon RDS; schema managed only through Django migrations |
| TECH-4 | Frontend | Vue 3 (Composition API) with Vite and Vue Router |
| TECH-5 | Client state | Pinia |
| TECH-6 | Server data | TanStack Query for Vue (or Pinia Colada) for caching, refetching and invalidating API data |
| TECH-7 | Payments | Stripe API in test mode |
| TECH-8 | Testing | pytest-django for the API; Vitest for the client |

### 5.3 AWS deployment

| ID | Requirement |
|---|---|
| DEP-1 | The built Vue app shall be served from Amazon S3 behind Amazon CloudFront. |
| DEP-2 | The Django API shall run on AWS Elastic Beanstalk or Amazon ECS on Fargate, behind a load balancer with HTTPS. |
| DEP-3 | Amazon RDS for PostgreSQL shall run in a private subnet, reachable only from the backend. |
| DEP-4 | Email shall be sent through Amazon SES (sandbox mode is fine). |

### 5.4 Technologies the Client considers relevant

Offerors are not required to use these and may use tools not listed, but must justify the tool chosen for each requirement:

- Django model constraints, including `CheckConstraint`, `UniqueConstraint` and PostgreSQL `ExclusionConstraint`
- `transaction.atomic()` and `select_for_update()`
- Django REST Framework viewsets, serializers and permission classes
- django-filter for search and filtering
- drf-spectacular for OpenAPI and Swagger UI
- Idempotency keys on payment requests
- A scheduled job (Celery beat, or a management command run by Amazon EventBridge) to release expired holds
- Stripe Payment Element, webhooks, and the Stripe CLI for local webhook testing
- Vue Router navigation guards and Pinia stores
- TanStack Query query invalidation after mutations
- GitHub Actions for tests, linting and deployment

## 6. Deliverables and oral presentation

All deliverables are due at the presentation. A requirement counts as met only if it works on the deployed site.

### 6.1 Deliverables

| ID | Deliverable |
|---|---|
| DEL-1 | Technical proposal following Attachment A |
| DEL-2 | Public GitHub repository with a README covering setup, architecture, environment variables and the live URL |
| DEL-3 | Application deployed and working on AWS |
| DEL-4 | Entity-relationship diagram of a data model that supports every requirement in this RFP |
| DEL-5 | Architecture diagram of the AWS deployment |
| DEL-6 | OpenAPI documentation for the API |
| DEL-7 | Full create, read, update and delete functionality for rooms, room types, amenities, reservations and user profiles |
| DEL-8 | Passing test suites for the backend and frontend, including the concurrent-booking test (EDGE-1) |
| DEL-9 | Sample data per Section 6.2 |
| DEL-10 | Evidence of structured development (NFR-6): backlog, schema sketch, design decision log, commit and pull-request history |

### 6.2 Sample data minimums

Reports must contain enough data to mean something:

| Entity | Minimum |
|---|---|
| Room types | 3 |
| Rooms | 20 |
| Guest accounts | 10 |
| Reservations | 30, a mix of past, upcoming and cancelled |
| Payments | 15, including at least one refund and one failed payment |

### 6.3 Oral presentation and live demonstration

The Client will confirm the time limit. The Offeror shall:

1. Walk through the data model and architecture and explain key design decisions.
2. Demonstrate a guest searching, booking, paying and receiving a confirmation.
3. Demonstrate a modification and a cancellation, with the refund visible in Stripe.
4. Show a failed payment and a successful retry.
5. Show that two simultaneous bookings for the same room cannot both succeed.
6. Prove access rules by working as at least two different roles.
7. Show the administrator's reservation dashboard and reports.
8. Answer questions about why things were built the way they were.

## 7. Proposal preparation instructions

The technical proposal shall follow the section order and numbering of Attachment A. Proposals that do not follow it may be rated lower on clarity or found noncompliant.

### 7.1 Format

*Not in the project document. Suggested defaults below; confirm or change.*

- Maximum [15] pages, excluding cover page, table of contents, compliance matrix and glossary.
- [11]-point font minimum, 1-inch margins, page numbers in the footer.
- Diagrams and tables count toward the page limit and must be legible at 100% zoom.
- Submit as PDF, named `[SolicitationNo]_[LastName].pdf`. Include the repository URL and live application URL on the cover page.

### 7.2 Content expectations

Evaluators read many proposals. Responses that make them search for answers will score lower.

| Expectation | What the Client wants to see | What the Client will treat as a weakness |
|---|---|---|
| Answer first | Each section opens with how the requirement is met. | Background or restating the RFP before the answer. |
| Traceability | Requirement IDs cited in the text, e.g., **[EDGE-1]**, next to the claim that meets them. | Requirements met only implicitly. |
| Client terminology | The RFP's terms: guest, Hotel Manager, Administrator, hold, reservation. | Renamed concepts that the evaluator must translate. |
| Verifiable claims | Mechanisms, numbers and evidence: constraint names, test names, file paths, timeouts in minutes. | "Robust," "seamless," "scalable," "best-in-class," "leverage." |
| Named actors | "The PostgreSQL exclusion constraint rejects the second insert." | Passive voice that hides which component acts. |
| Readability | Sentences under 25 words; paragraphs of four sentences or fewer. | Long chained sentences. |
| Defined terms | Acronyms spelled out on first use and listed in the glossary. | Undefined acronyms or inconsistent names for one concept. |
| Visual structure | Diagrams for architecture and data model; tables for comparisons; numbered steps for flows. | Architecture described only in prose. |
| Honest limits | Assumptions, unfinished items and known defects stated plainly. | Claims the demonstration cannot support. |
| Two audiences | A plain-language summary for business reviewers, with technical detail beneath for engineers. | Content readable only by engineers. |

Use *will* for commitments and *can* for capabilities. Reserve *shall* for quoting this RFP.

### 7.3 Questions

Submit questions in writing by the date in Section 9, citing requirement IDs. The Client will answer all questions and share answers with all Offerors.

## 8. Evaluation factors

The Client will evaluate the written proposal, the deployed application and the presentation together against four factors. Any requirement ID that is unaddressed, or claimed but not working on the deployed site, is a deficiency.

| Factor | What strong work looks like |
|---|---|
| 1. Technical architecture and design | Every model and relationship has a clear purpose. Django apps have focused responsibilities. Business rules are enforced in the database and API, not just the UI. The Offeror can justify each choice. |
| 2. User interface and experience | Each role has a clean place to work. Guests can find, book and pay for a room without help. Errors are clear and recoverable. The UI works on every screen size. |
| 3. Functional and non-functional requirements | Every requirement works on the deployed site. Access is correct for each role tested. Concurrent bookings and failed payments are handled. Code is documented, linted and tested. |
| 4. Structured development approach | There is evidence of planning before building, such as a backlog, a schema sketch, or a list of design decisions. Work arrives in small commits and pull requests. The Offeror can explain the trade-offs considered. |

Each factor receives one of the following ratings:

| Rating | Definition |
|---|---|
| Outstanding | Meets every requirement with strengths that clearly exceed them; no weaknesses. |
| Good | Meets every requirement with some strengths; minor weaknesses only. |
| Acceptable | Meets every requirement; strengths and weaknesses offset. |
| Marginal | One or more requirements not clearly met; significant weaknesses. |
| Unacceptable | One or more deficiencies. |

Unsupported claims in the written proposal are weaknesses. A claim contradicted by the demonstration is a significant weakness.

## 9. Procurement schedule

*The project document gives only the four-week timeline. The milestones below are suggested; confirm or change.*

All dates are calendar days after the RFP issue date (Day 0).

| Day | Milestone | Offeror submits |
|---|---|---|
| 0 | RFP issued | n/a |
| [3] | Written questions due | Questions referencing requirement IDs |
| [5] | Answers published | n/a |
| [7] | Design review | Backlog, draft ERD, draft AWS architecture diagram, initial design decisions |
| [18] | Progress review | Deployed URL with the booking flow working end to end; repository link |
| [26] | Final submission | Technical proposal (PDF), repository URL, live URL |
| [27–28] | Presentations and live demonstrations | Presentation per Section 6.3 |

The Offeror's repository and AWS environment must remain available, unchanged, from final submission until results are announced.

---

## Attachment A: Technical proposal response template

The Offeror shall organize the technical proposal in the order below. *Response guidance* lines state what is expected in each section; delete them, and replace every `[bracketed placeholder]`, before submission. Page budgets are recommendations within the page limit.

> **Draft status.** Design content below is filled in as a *planned* design, written with "will". Nothing is deployed yet, so every Status, Evidence, test count, URL and "known limitation" field is left blank. Fill those in only from the deployed system.
>
> **Built so far (not deployed):** user accounts, roles and sign-in (issue #3), on the `booking` branch. Sections A.4.4, A.5, A.6, A.7, A.9, A.11, A.13 and A.14 now describe that build: GitHub sign-in, the custom `User` model with no separate profile table, the permission classes and endpoints as named in code, and the Vue routes. Design rationale is in `docs/decisions.md`; the data model is in `docs/erd.md`.

### A.1 Cover page and executive summary (½ page)

*Response guidance:* Cover page lists the solicitation number, Offeror, name, date, repository URL and live URL. The summary is written for a business reviewer: no acronyms beyond AWS, API and UI. Write it last.

**Cover page:** Solicitation no. [ ] · Offeror [ ] · Name [ ] · Date [ ] · Repository URL [ ] · Live URL [ ]

1. **Solution:** A web platform where guests find, book and pay for hotel rooms, managers maintain rooms and prices, and administrators see reservations, payments and occupancy.
2. **How it works:** Guests search by dates and guest count, hold a room for 15 minutes, and pay by card or wallet through Stripe. The platform confirms the booking and emails a receipt once Stripe reports the payment.
3. **Why the Hotel can trust it:**
   - The database itself will reject a second overlapping booking for a room, so two guests cannot hold the same night.
   - Each payment attempt will carry one idempotency key, so a double-click cannot charge twice.
   - Card numbers will go from the guest's browser straight to Stripe and will never reach the Hotel's servers.
   - An automated concurrency test and a live demonstration will prove the first two points.
4. **Status:** [What is live on the deployed site today; anything not complete.]

### A.2 Requirements compliance matrix (not counted)

*Response guidance:* One row per requirement ID. Evidence must let an evaluator verify the claim in under a minute: a test name, a file path, a migration, a URL or a demo step. Complete this last and check every reference.

*The "Proposal section" column is pre-filled from the design below. Status and Evidence stay blank until the system is deployed.*

| ID | Proposal section | Status (Met / Partial / Not met) | Evidence |
|---|---|---|---|
| AUTH-1 | A.4.4 | [ ] | [e.g., allauth config in settings; live sign-in with GitHub] |
| AUTH-2 | A.6.2, A.9 | [ ] | [ ] |
| AUTH-3 | A.6.2 | [ ] | [ ] |
| AUTH-4 | A.6.2 | [ ] | [ ] |
| AUTH-5 | A.4.4, A.11 | [ ] | [ ] |
| AUTH-6 | A.6.2 | [ ] | [ ] |
| PROF-1a | A.6.2, A.7 | [ ] | [ ] |
| PROF-1b | A.6.2, A.7 | [ ] | [ ] |
| PROF-1c | A.6.2, A.9 | [ ] | [ ] |
| PROF-1d | A.6.2, A.7 | [ ] | [ ] |
| ROOM-1 | A.6.2 | [ ] | [ ] |
| ROOM-2a | A.3, A.5.2 | [ ] | [ ] |
| ROOM-2b | A.5.2, A.6.2 | [ ] | [ ] |
| ROOM-2c | A.5.2, A.6.2 | [ ] | [ ] |
| ROOM-3 | A.7 | [ ] | [ ] |
| ROOM-4 | A.5.3 | [ ] | [ ] |
| RES-1a | A.7 | [ ] | [ ] |
| RES-1b | A.7 | [ ] | [ ] |
| RES-1c | A.7 | [ ] | [ ] |
| RES-2 | A.7 | [ ] | [ ] |
| RES-3 | A.8.4 | [ ] | [ ] |
| RES-4 | A.8.1 | [ ] | [ ] |
| RES-5 | A.7 | [ ] | [ ] |
| RES-6 | A.3, A.8.5 | [ ] | [ ] |
| RES-7a | A.8.5 | [ ] | [ ] |
| RES-7b | A.8.5 | [ ] | [ ] |
| RES-8 | A.6.2, A.7 | [ ] | [ ] |
| RES-9 | A.6.2 | [ ] | [ ] |
| PAY-1 | A.4.3 | [ ] | [ ] |
| PAY-2a | A.8.4 | [ ] | [ ] |
| PAY-2b | A.8.4 | [ ] | [ ] |
| PAY-3 | A.8.4 | [ ] | [ ] |
| PAY-4a | A.8.5 | [ ] | [ ] |
| PAY-4b | A.8.5 | [ ] | [ ] |
| PAY-5 | A.9 | [ ] | [ ] |
| PAY-6a | A.6.2 | [ ] | [ ] |
| PAY-6b | A.6.2 | [ ] | [ ] |
| PAY-7 | A.6.2 | [ ] | [ ] |
| EDGE-1a | A.8.1 | [ ] | [ ] |
| EDGE-1b | A.5.3, A.8.1 | [ ] | [constraint name; migration file] |
| EDGE-1c | A.8.1, A.10 | [ ] | [e.g., test_concurrent_booking_only_one_succeeds] |
| EDGE-2a | A.6.3, A.8.4 | [ ] | [ ] |
| EDGE-2b | A.8.4 | [ ] | [ ] |
| EDGE-2c | A.8.2 | [ ] | [ ] |
| EDGE-2d | A.8.2 | [ ] | [ ] |
| EDGE-2e | A.8.3 | [ ] | [ ] |
| EDGE-3a | A.8.6 | [ ] | [ ] |
| EDGE-3b | A.8.6 | [ ] | [ ] |
| UX-1 | A.7 | [ ] | [ ] |
| UX-2 | A.7 | [ ] | [ ] |
| UX-3 | A.7 | [ ] | [ ] |
| UX-4 | A.6.3 | [ ] | [ ] |
| UX-5 | A.7 | [ ] | [ ] |
| NFR-1 | A.5.3 | [ ] | [ ] |
| NFR-2 | A.6.4 | [ ] | [ ] |
| NFR-3 | A.10 | [ ] | [ ] |
| NFR-4 | A.10 | [ ] | [ ] |
| NFR-5 | A.9 | [ ] | [ ] |
| NFR-6 | A.11 | [ ] | [ ] |
| TECH-1 | A.4.3 | [ ] | [Version from pyproject.toml] |
| TECH-2 | A.4.4 | [ ] | [Version from pyproject.toml] |
| TECH-3 | A.4.3, A.5 | [ ] | [ ] |
| TECH-4 | A.7 | [ ] | [Version from package.json] |
| TECH-5 | A.7 | [ ] | [Version from package.json] |
| TECH-6 | A.7 | [ ] | [Version from package.json] |
| TECH-7 | A.8.4 | [ ] | [ ] |
| TECH-8 | A.10 | [ ] | [ ] |
| DEP-1 | A.4.3 | [ ] | [ ] |
| DEP-2 | A.4.3, A.9 | [ ] | [ ] |
| DEP-3 | A.4.3, A.9 | [ ] | [ ] |
| DEP-4 | A.4.3 | [ ] | [ ] |
| DEL-1 | This document | [ ] | [ ] |
| DEL-2 | A.12 | [ ] | [Repository link] |
| DEL-3 | A.12 | [ ] | [Live URL] |
| DEL-4 | A.5.1 | [ ] | [ ] |
| DEL-5 | A.4.2 | [ ] | [ ] |
| DEL-6 | A.10 | [ ] | [OpenAPI URL] |
| DEL-7 | A.6.2 | [ ] | [ ] |
| DEL-8 | A.10 | [ ] | [ ] |
| DEL-9 | A.12 | [ ] | [ ] |
| DEL-10 | A.11 | [ ] | [Backlog link; decision log] |

### A.3 Understanding of the requirement (½ page)

*Response guidance:* Show you understand the Hotel's problem and priorities. Do not repeat the RFP text.

- **Critical success factors:**
  1. No room is ever sold twice for the same night, even under simultaneous requests.
  2. No guest is ever charged twice, and every refund and receipt matches what Stripe recorded.
  3. A guest can search, book and pay on a phone without help.
  4. Managers' price and room changes reach guests without a redeploy, and administrators can trust the reports.
- **Cancellation policy as implemented (RES-6):** *Proposed.* A guest who cancels at least 48 hours before check-in will receive a full refund. A guest who cancels later will receive no refund. Administrator-initiated cancellations will refund in full, because the Hotel, not the guest, caused them. Two time bands keep the rule easy to test and to explain to guests. [Confirm or change the numbers.]
- **Pricing model (ROOM-2a):** *Proposed.* One nightly rate per room type. The reservation will store the total price at booking time, so a later rate change does not alter existing reservations. A modification will be priced at the current rate for the new selection, and the difference is charged or refunded. [Confirm or change.]
- **Interpretations:**
  - "Availability" means a room has no active reservation and no manager block for the requested nights.
  - "Check-out after check-in" means a stay of at least one night, and the check-out night is not occupied.
  - "Receipt" means the Stripe-hosted receipt link, stored as a URL and also sent by email.

### A.4 Solution architecture and AWS deployment (2 pages)

*Response guidance:* Open with a three-sentence overview, then the diagram, then the component table. Every component names the service that implements it and the requirement IDs it satisfies.

**A.4.1 Overview.** The browser loads the Vue app from CloudFront, which serves static files from S3. Requests to `/api/*` go through CloudFront to an Application Load Balancer and then to Django containers on ECS Fargate. The API reads and writes PostgreSQL on RDS in a private subnet, charges cards through Stripe, sends email through SES, and signs users in through GitHub.

**A.4.2 AWS architecture diagram.** [Insert diagram showing VPC, public and private subnets, security groups, the HTTPS path, Secrets Manager or SSM, and Stripe webhook ingress. Number the request flow and add a legend.]

*Diagram contents to draw:*

1. Browser → CloudFront (HTTPS, one domain).
2. CloudFront default behavior → S3 (private bucket, origin access control).
3. CloudFront `/api/*` behavior → ALB (public subnets, ACM certificate).
4. ALB → ECS Fargate tasks (private subnets).
5. Tasks → RDS PostgreSQL (private subnets; security group allows port 5432 only from the task security group).
6. Tasks → Secrets Manager (secrets injected at task start).
7. Tasks → Stripe, SES and GitHub OAuth (outbound through NAT gateway).
8. Stripe → `/api/webhooks/stripe/` (inbound through CloudFront and ALB).
9. EventBridge Scheduler → ECS RunTask (hold-release command).

**A.4.3 Components.**

| Component | Implementing service | Responsibility | Requirement IDs |
|---|---|---|---|
| Frontend hosting | S3 + CloudFront | Serves the built Vue app over HTTPS and routes `/api/*` to the API on the same domain. | DEP-1 |
| API runtime | ECS Fargate behind an Application Load Balancer | Runs Django and DRF containers, terminates HTTPS at the load balancer, and scales by task count. | DEP-2, TECH-1 |
| Database | RDS PostgreSQL (private subnets) | Stores all data and enforces constraints. Reachable only from the API task security group. | DEP-3, TECH-3 |
| Email | SES (sandbox) | Sends booking confirmations and receipts. | RES-3, DEP-4 |
| Secrets | Secrets Manager | Holds the database credentials, Django secret key, OAuth secrets and Stripe keys. | NFR-5 |
| Scheduled hold release | EventBridge Scheduler + ECS RunTask | Runs the `release_expired_holds` command every minute. | EDGE-2d |
| Payments | Stripe (test mode) behind a `PaymentGateway` interface | Creates Payment Intents, refunds and receipts. The interface lets a simulated gateway replace Stripe in tests. | PAY-1, TECH-7 |
| Container images | ECR | Stores API images built by CI. | DEP-2 |
| Logs and alarms | CloudWatch | Collects application logs and raises alarms. | A.12 |

**A.4.4 Client authentication decision (AUTH-1, AUTH-5).** The client uses secure session cookies, not tokens. django-allauth runs in headless mode as a JSON API under `/api/auth/browser/v1/`. It signs the user in with GitHub (or with email and password as a fallback) and sets an `HttpOnly`, `Secure`, `SameSite=Lax` session cookie. The Vue app sends Django's CSRF token in an `X-CSRFToken` header on every unsafe request.

- **One origin everywhere.** In development, the Vite server forwards `/api/*` to Django and keeps the browser's `Host` header (`changeOrigin: false`), so Django builds the GitHub callback URL on the app's own address. In production, CloudFront forwards `/api/*` to the load balancer, and `DJANGO_BEHIND_PROXY=True` makes Django trust the forwarded host and protocol.
- **GitHub is optional per environment.** The provider appears only when `GITHUB_CLIENT_ID` and `GITHUB_CLIENT_SECRET` are set. Development and production use separate GitHub OAuth apps owned by the FieldSight-G3 organization. The production secret lives only in Secrets Manager.

| Trade-off | Session cookie (chosen) | JWT in browser storage |
|---|---|---|
| XSS exposure | Script cannot read an `HttpOnly` cookie. | A script that runs on the page can read and steal the token. |
| CSRF exposure | Needs CSRF protection. Django's CSRF token and `SameSite` cover it. | Not exposed if sent in a header, but needs careful storage. |
| Expiry and refresh | The server holds the session, so expiry and sign-out are simple to enforce and warn about (EDGE-3). | Needs refresh tokens and a rotation scheme. |
| Domain setup | Needs one domain. CloudFront serves the app and `/api/*` together. | Works across domains but needs CORS. |
| Fit with allauth | Native. | Needs extra packages. |

### A.5 Data model (2 pages)

*Response guidance:* Insert the ERD, then explain each entity in one line. Evaluators will ask why each model and relationship exists.

**A.5.1 Entity-relationship diagram.** [Insert ERD. Source: `docs/erd.md`.]

**A.5.2 Entities.**

| Entity | Purpose | Key relationships |
|---|---|---|
| User (`accounts.User`, built) | Identity, sign-in by email (no username), personal information, phone, stay preferences and the Stripe customer ID. Closing an account sets `is_active` to false instead of deleting the row. There is no separate profile table: every user has exactly one profile, and it is read on most requests. | Has one role (Group), many SocialAccounts, SavedPaymentMethods and Reservations. |
| Group (Django, built) | A role: Guest, Manager (Hotel Manager) or Administrator (`Admin` in code). Created by a data migration. | Each User belongs to exactly one. |
| SocialAccount (django-allauth, built) | Links a User to their GitHub account by GitHub user ID. No GitHub access token is stored. | Belongs to one User. |
| SavedPaymentMethod | Stores a Stripe payment-method ID only. Brand and last four digits are read from Stripe when shown. | Many per User. |
| Amenity | A feature such as Wi-Fi or pool, managed by Hotel Managers. | Many-to-many with RoomType. |
| RoomType | A category with a nightly rate and description. | Has many Rooms. Has many Amenities. |
| Room | A bookable room with a maximum guest capacity. | Belongs to one RoomType. Has many Reservations and RoomBlocks. |
| RoomBlock | A manager-set period when a room is unavailable. | Belongs to one Room. |
| Reservation | A guest's stay: dates, guest count, total price and status (held, confirmed, cancelled, expired). | Belongs to one User and one Room. Has many Payments. |
| Payment | One Stripe charge or refund, with its Payment Intent or Refund ID, amount, status, idempotency key and receipt URL. | Belongs to one Reservation. A refund points to its charge. |
| StripeEvent | Records each processed webhook event ID so a repeated event is ignored. | None. |

**A.5.3 Database-enforced rules.**

| Rule | Constraint name | Type (Check / Unique / Exclusion / FK) | Requirement IDs |
|---|---|---|---|
| Check-out after check-in | `reservation_checkout_after_checkin` | Check | NFR-1 |
| Guest count at least 1 | `reservation_guest_count_positive` | Check | NFR-1 |
| Room capacity at least 1 | `room_max_guests_positive` | Check | ROOM-4 |
| Guests ≤ room capacity | `reservation_guests_within_capacity` | Constraint trigger (a Check cannot read another table) | ROOM-4 |
| No overlapping active reservations per room | `reservation_no_overlapping_active_stays` | Exclusion (room equal, stay range overlaps, where status is held or confirmed) | EDGE-1b, RES-4 |
| No overlap between a room block and active reservations | `roomblock_no_overlap` | Exclusion | RES-4 |
| Non-negative prices, amounts and refunds | `roomtype_rate_nonnegative`, `reservation_total_nonnegative`, `payment_amount_nonnegative` | Check | NFR-1 |
| One payment per idempotency key | `payment_idempotency_key_unique` | Unique | EDGE-2e |
| One processing per Stripe event | `stripeevent_event_id_unique` | Unique | PAY-3 |
| Room belongs to a room type | foreign key, `PROTECT` on delete | FK | ROOM-1 |
| One account per email, whatever the capitalization (built) | unique index on `email`, plus `accounts_user_email_lowercase` | Unique + Check (`email = lower(email)`) | NFR-1, NFR-2 |
| One user per Stripe customer (built) | `accounts_user_stripe_customer_id_unique` | Partial Unique (ignores empty values) | PAY-5, NFR-2 |
| Reservations and payments keep their guest | foreign keys to `settings.AUTH_USER_MODEL`, `PROTECT` on delete; accounts are closed, never deleted | FK | PAY-6a, PAY-7 |

### A.6 API design (1½ pages)

*Response guidance:* Show how responsibilities are split across Django apps, which roles reach which endpoints, and what an error looks like.

**A.6.1 Django apps.**

| App | Responsibility | Models owned |
|---|---|---|
| `accounts` (built) | Custom user model and profile endpoint, roles (`roles.py`, `set_role` command), DRF permission classes (`permissions.py`), sign-in rules for django-allauth (`adapters.py`); later, saved payment-method references | User, SavedPaymentMethod |
| `catalog` | Room types, rooms, amenities, blocks and availability search | RoomType, Room, Amenity, RoomBlock |
| `reservations` | Holds, confirmation, modification, cancellation and hold release | Reservation |
| `payments` | Stripe gateway, Payment Intents, refunds, webhooks and receipts | Payment, StripeEvent |
| `reports` | Occupancy and revenue queries, CSV export | None |
| `core` | Health check, error handler, shared base models | None |

**A.6.2 Endpoint and permission matrix.**

| Endpoint | Methods | Guest | Hotel Manager | Administrator | Permission class |
|---|---|---|---|---|---|
| `/api/rooms/`, `/api/room-types/`, `/api/amenities/` | GET | Yes, signed out too | Yes | Yes | `IsManagerOrReadOnly` |
| `/api/rooms/`, `/api/room-types/`, `/api/amenities/` | POST, PUT, PATCH, DELETE | No | Yes | Yes | `IsManagerOrReadOnly` |
| `/api/rooms/{id}/blocks/` | GET, POST, DELETE | No | Yes | Yes | `IsManager` |
| `/api/availability/` | GET | Yes, signed out too | Yes | Yes | `AllowAny` |
| `/api/reservations/` | GET (own) | Yes | Yes | All reservations | `IsAuthenticated`, queryset scoped by role |
| `/api/reservations/` | POST (create hold) | Yes | Yes | Yes | `IsAuthenticated` |
| `/api/reservations/{id}/` | GET, PATCH (modify) | Own only | Own only | Any | `IsOwnerOrAdmin` |
| `/api/reservations/{id}/cancel/` | POST | Own only | Own only | Any | `IsOwnerOrAdmin` |
| `/api/payments/intents/` | POST | Own reservation | Own reservation | Any | `IsOwnerOrAdmin` |
| `/api/payments/{id}/receipt/` | GET | Own only | Own only | Any | `IsOwnerOrAdmin` |
| `/api/payments/` | GET | No | No | Yes | `IsAdmin` |
| `/api/webhooks/stripe/` | POST | Stripe only | Stripe only | Stripe only | Stripe signature check, no user login |
| `/api/reports/occupancy/`, `/api/reports/revenue/` | GET | No | No | Yes | `IsAdmin` |
| `/api/reports/payments.csv` | GET | No | No | Yes | `IsAdmin` |
| `/api/users/`, `/api/users/{id}/roles/` | GET, PUT | No | No | Yes | `IsAdmin` |
| `/api/users/me/` (built) | GET, PATCH, DELETE (close account) | Own | Own | Own | `IsAuthenticated` |
| `/api/users/me/payment-methods/` | GET, POST, DELETE | Own | Own | Own | `IsAuthenticated` |
| `/api/auth/browser/v1/…` (built, django-allauth) | config, sign-in, sign-up, sign-out, session, GitHub redirect | Yes | Yes | Yes | allauth; signed out returns 401 |
| `/api/accounts/github/login/callback/` (built) | GET | GitHub only | GitHub only | GitHub only | OAuth `state` check |
| `/api/schema/`, `/api/docs/`, `/api/auth/openapi.json` | GET | Yes | Yes | Yes | Public |

*Role checks (built, `apps/accounts/permissions.py`).* Roles are ranked Guest < Manager < Admin, so a role check passes for that role or higher, and a superuser always counts as Admin. `IsOwnerOrAdmin` checks one object and reads the owner from the view's `owner_field` (default `user`). It does not filter lists: each list endpoint must also scope its queryset to the signed-in user.

**A.6.3 Error contract (UX-4).** Every error will use one body shape and a stable `code`.

```json
{
  "error": {
    "code": "room_unavailable",
    "message": "That room was just booked for your dates. Please choose different dates or another room.",
    "details": { "room_id": 12, "check_in": "2027-03-04", "check_out": "2027-03-07" },
    "request_id": "7f3c9e1a"
  }
}
```

| Code | HTTP | Client message |
|---|---|---|
| `validation_error` | 400 | Field-level messages beside each input. |
| `capacity_exceeded` | 400 | "This room sleeps at most N guests." |
| `not_authenticated` | 401 | Redirect to sign-in, keeping the booking draft. |
| `payment_failed` | 402 | The Stripe decline reason in plain words, with a Retry button. |
| `permission_denied` | 403 | "You don't have access to this page." |
| `not_found` | 404 | "We couldn't find that." |
| `room_unavailable` | 409 | Suggests changing dates or choosing another room. |
| `hold_expired` | 409 | "Your hold expired. Check availability again." |
| `cancellation_not_allowed` | 409 | Explains the policy and the refund amount. |
| `idempotency_conflict` | 409 | Resumes the existing payment attempt. |

**A.6.4 Where business logic lives (NFR-2).** Views will only parse input and call services. The rules live in:

- `reservations/services.py`: `create_hold`, `confirm_reservation`, `modify_reservation`, `cancel_reservation`, `release_expired_holds`.
- `catalog/services.py`: `search_availability`.
- `reservations/pricing.py`: `price_stay`, `price_difference`, `refund_amount_for_cancellation`.
- `payments/services.py`: `create_payment_intent`, `issue_refund`, `handle_stripe_event`.
- `payments/gateway.py`: the `PaymentGateway` interface, with a Stripe implementation and a fake one for tests.

### A.7 Frontend design (1 page)

*Response guidance:* Show the route map with role guards and explain what state lives where.

- **Routes and guards (UX-2):** A global Vue Router guard (built, `src/router/guards.js`) waits for the session store to load, then reads `meta.requiresAuth` and `meta.role` on the route. On denial it redirects an unauthenticated user to `/login?next=…` and a signed-in user without the role to `/forbidden`. Pages such as `/login` are marked `guestOnly` and send a signed-in user to `/profile`.

| Route | Role required | On denial |
|---|---|---|
| `/login`, `/register` (built) | None; signed-out only | Signed-in user goes to `/profile` |
| `/auth/callback`, `/auth/provider-signup` (built) | None | GitHub errors are shown on the sign-in page |
| `/profile` (built) | Guest and above | Redirect to `/login?next=…` |
| `/rooms`, `/rooms/:id` | None; browsing does not need an account | n/a |
| `/book/:roomTypeId` (checkout) | Guest and above | Redirect to `/login?next=…`, draft kept |
| `/reservations` | Guest and above | Redirect to `/login?next=…` |
| `/manage/rooms`, `/manage/room-types`, `/manage/amenities` | Hotel Manager, Administrator (`meta: { role: 'Manager' }`) | `/forbidden` |
| `/admin/reservations`, `/admin/payments`, `/admin/reports`, `/admin/users` | Administrator (`meta: { role: 'Admin' }`) | `/forbidden` |

- **State split (TECH-5, TECH-6):** Pinia will hold only client state: the signed-in user and roles, session expiry time, and the booking draft. TanStack Query will hold server data: rooms, availability, reservations, payments and reports.

| Mutation | Queries invalidated |
|---|---|
| Create hold | availability, reservations |
| Payment confirmed | reservations, payments |
| Modify or cancel reservation | reservations, payments, availability |
| Edit room, room type, amenity or block | rooms, availability |
| Change user role | users |

- **Search filters in the URL (UX-3):** `/rooms?check_in=2027-03-04&check_out=2027-03-07&guests=2&min_price=80&max_price=200&room_type=deluxe&amenities=wifi,pool&sort=price`. The page reads its filters from the URL and writes changes back to it.
- **Design system and responsiveness (UX-1, UX-5):** Vuetify 4 with one dark theme, `willowDark` (green primary `#8fd19e`), under the site name Willow. Every page will be tested at 360, 768 and 1280 pixel widths. Tables become cards on narrow screens.
- **Manager changes (ROOM-3):** Guest queries refetch every 30 seconds and when the window regains focus, so changes appear within 30 seconds.

### A.8 Booking integrity and payments (2½ pages)

*Response guidance:* This is the section the Client cares about most. For each item, give the mechanism, the failure it prevents and the evidence.

**A.8.1 Overbooking prevention (EDGE-1, RES-4).** The PostgreSQL exclusion constraint `reservation_no_overlapping_active_stays` rejects a second held or confirmed reservation whose date range overlaps for the same room. `create_hold` runs inside `transaction.atomic()` and relies on that constraint for correctness. It catches the resulting `IntegrityError` and raises `RoomUnavailable`, which the API returns as a 409. The constraint covers every code path, including the admin tools and future code.

*Concurrency test design.* `test_concurrent_booking_only_one_succeeds` uses `pytest-django` with `transaction=True` against real PostgreSQL. It starts 10 threads, each with its own database connection, held at a barrier. All 10 call `create_hold` for the same room and dates at once. The test asserts exactly 1 success, 9 `RoomUnavailable` errors, and 1 reservation row in the database. [Path: `backend/reservations/tests/test_concurrency.py`.]

**A.8.2 Reservation hold lifecycle (EDGE-2).** A reservation starts as `held` when the guest begins checkout.

```mermaid
stateDiagram-v2
    [*] --> held: guest starts checkout
    held --> confirmed: webhook payment_intent.succeeded
    held --> expired: hold timer ends (15 min)
    held --> cancelled: guest abandons checkout
    confirmed --> cancelled: guest or administrator cancels
    expired --> [*]
    cancelled --> [*]
```

The hold lasts 15 minutes. The `release_expired_holds` management command sets expired holds to `expired`, which frees the room. EventBridge Scheduler runs it every minute as an ECS task, so a hold is released within 2 minutes of expiry. `create_hold` also releases expired holds for the requested room before inserting, so a guest never waits for the job.

**A.8.3 Duplicate-charge prevention (EDGE-2).** The browser sends an `Idempotency-Key` UUID, created once per checkout attempt. The API stores it on `Payment` under a unique constraint and passes it to Stripe as Stripe's own idempotency key. A double-click returns the first Payment Intent instead of creating a second. The Pay button is also disabled while a request is in flight. A retry after a decline reuses the same Payment Intent, so one reservation has one charge.

**A.8.4 Payment flow (PAY-2, PAY-3).**

1. The guest submits checkout. The API creates the `held` reservation and computes the total on the server.
2. The API creates a Stripe customer for the user if none exists.
3. The API creates a Payment Intent for the server-computed amount, using the idempotency key, and returns its `client_secret`.
4. The Vue app mounts Stripe's Payment Element. The guest pays by card or a wallet such as Apple Pay or Google Pay. Card details go from the browser to Stripe only.
5. Stripe sends `payment_intent.succeeded` to `/api/webhooks/stripe/`.
6. The API verifies the Stripe signature and rejects the request if it fails. It inserts the event ID into `StripeEvent`. A duplicate event hits the unique constraint and returns 200 without further work.
7. In one transaction, the API marks the payment `succeeded` and the reservation `confirmed`.
8. After the transaction commits, the API sends the confirmation email with the receipt link through SES.
9. On `payment_intent.payment_failed`, the API marks the payment `failed`. The hold stays until it expires, and the guest sees the decline reason and a Retry button.

**A.8.5 Modifications, cancellations and refunds (RES-6, RES-7, PAY-4).**

- **Modification:** `modify_reservation` checks availability and capacity for the new selection inside a transaction. It computes `price_difference = new_total − amount_paid`. A positive difference creates a new Payment Intent for that amount. A negative difference issues a Stripe refund for it. The reservation changes only after the payment or refund succeeds.
- **Cancellation:** `refund_amount_for_cancellation` applies the policy in A.3. The API issues a Stripe refund with an idempotency key, then sets the reservation to `cancelled`, which frees the room.
- **Receipts:** The API stores Stripe's receipt URL on each successful `Payment` and includes it in the confirmation email. Refunds are recorded as `Payment` rows of kind `refund`, linked to the original charge.

**A.8.6 Session expiration (EDGE-3).** The session will last 30 minutes of inactivity. The client polls a session-expiry endpoint every 60 seconds and shows a dialog 5 minutes before expiry. The dialog offers "Stay signed in", which extends the session. django-allauth's `GET /api/auth/browser/v1/auth/session` reports whether the user is signed in but not when the session expires, so this endpoint is still to be built. The booking draft (dates, room type, guests, hold ID) is kept in `sessionStorage` through the Pinia store and in the server-side `held` reservation. After a forced sign-in, the guest returns to `?next=` and the store restores the draft. The page then reloads the hold if it is still active, or rechecks availability if it expired.

### A.9 Security (1 page)

*Response guidance:* Map each control to a requirement and to evidence.

| Control | Implementation | Requirement IDs | Evidence |
|---|---|---|---|
| Card data exclusion | Payment Element sends card data from the browser to Stripe. The database stores only Stripe customer, payment-method, Payment Intent and refund IDs. | PAY-5 | [Schema showing only Stripe IDs stored] |
| Secret storage | Secrets Manager holds all secrets. ECS injects them as environment variables at task start. The repository holds none. | NFR-5 | [Secret scan in CI; task definition] |
| Endpoint authorization | Every view declares a DRF permission class. Querysets are scoped by role. Default permission is deny. | AUTH-2, AUTH-3 | [Permission tests per role and endpoint] |
| Webhook authenticity | The API verifies the Stripe signature on every webhook call. | PAY-3 | [Test with a bad signature] |
| Network isolation | RDS sits in private subnets. Its security group accepts port 5432 only from the API task security group. | DEP-3 | [Security group rules] |
| Transport security | ACM certificate on the ALB. HTTP redirects to HTTPS. CloudFront serves HTTPS only. Cookies are `Secure`. | DEP-2 | [ ] |
| Session and CSRF | `HttpOnly`, `Secure`, `SameSite=Lax` cookies. Django CSRF protection on unsafe methods. | AUTH-5 | [ ] |
| GitHub sign-in | Asks only for the `user:email` scope and stores no GitHub access token. A GitHub email that matches an existing password account is not linked automatically; the user must confirm. A reused or forged `state` is rejected. | AUTH-1, AUTH-5 | [ ] |
| Closed accounts | Closing an account deactivates it and signs the user out. Password and GitHub sign-in both refuse it with the code `account_closed`, and the site shows the support address to reopen it. A wrong password on a closed account reveals nothing. | PROF-1d | [ ] |
| Role changes | New accounts are Guests. Roles change only through Django admin, `manage.py set_role`, or the planned admin screen. If `ADMIN_EMAIL_DOMAINS` is set, a new account whose GitHub-verified email is in that domain becomes Admin; it never becomes a superuser. Leave it empty in production unless the domain is controlled. | AUTH-2, AUTH-6 | [ ] |

### A.10 Testing and code quality (1 page)

*Response guidance:* Report numbers, not intentions.

- **Test inventory:** [Backend tests: count and areas. Frontend tests: count and areas. Coverage if measured.] *Planned areas:* backend — models and constraints, services, permissions per role, webhook handling, concurrency; frontend — route guards, stores, filter-to-URL sync, error-message mapping. *Accounts tests written so far:* backend (`backend/apps/accounts/tests/`) — user model and email rules, roles and the role migration, permission classes, the profile API, GitHub sign-in against a fake GitHub, and staff auto-Admin; frontend (`frontend/src/**/__tests__/`) — roles, error mapping, route guards, the session store, the sign-in page and the GitHub callback page.
- **Concurrency test (EDGE-1):** `test_concurrent_booking_only_one_succeeds`, [file path]. Run with `pytest -k concurrent`.
- **Linting and formatting (NFR-4):** Ruff for Python. ESLint and Prettier for JavaScript. Pre-commit hooks locally, and the same checks required in CI. [Config file paths.]
- **Documentation (NFR-3):** Google-style docstrings on modules, classes and public functions. JSDoc on composables, stores and utilities. drf-spectacular serves the OpenAPI schema at `/api/schema/` and Swagger UI at `/api/docs/`.
- **CI/CD:** GitHub Actions: lint → test (with a PostgreSQL service container) → build → deploy.

### A.11 Development approach and design decisions (1 page)

*Response guidance:* Evidence of planning before building (NFR-6). Link the backlog and summarize the decisions an evaluator is most likely to question.

| # | Decision | Options considered | Choice and reason |
|---|---|---|---|
| D1 | Client auth mechanism | JWT, session cookies | Session cookies. `HttpOnly` cookies resist token theft, allauth supports them natively, and one CloudFront domain avoids CORS. |
| D2 | Overbooking enforcement | Application-level check; `select_for_update()` on the room row; PostgreSQL exclusion constraint | Exclusion constraint. It protects every code path and needs no lock ordering. The service catches its error. |
| D3 | API runtime | Elastic Beanstalk, ECS Fargate | ECS Fargate. Containers match local development, and the same image runs the scheduled release job. |
| D4 | Hold release | Celery beat with a broker; EventBridge Scheduler + management command | EventBridge Scheduler. It needs no broker or extra container, and a failed run is simply retried a minute later. |
| D5 | Server-data library | TanStack Query, Pinia Colada | TanStack Query. It is widely documented and supports invalidation by key. |
| D6 | Pricing model | One rate per room type; rates by date | One rate per room type, with the total stored on the reservation. It keeps modifications simple to price and test. |
| D7 | Capacity rule in the database | Snapshot column with a Check; constraint trigger | Constraint trigger. A Check cannot read `Room.max_guests`, and a snapshot could drift. |
| D8 | Sign-in provider | Google, GitHub | GitHub. The team and evaluators already have GitHub accounts, and the OAuth apps can belong to the FieldSight-G3 organization instead of a personal account. Email and password remain as a fallback. |
| D9 | Where profile data lives | Separate Profile table; fields on a custom User | Fields on a custom `accounts.User`. Every user has exactly one profile, so a second table adds a join and a way for the two to get out of step. The custom model had to exist before the first migration. |
| D10 | How roles are stored | A role field; Django groups | Django groups, one per user. Django admin can already edit them, and permission classes rank them so a Manager passes Guest checks. |
| D11 | Closing an account | Delete the row; deactivate it | Deactivate it. Reservations and payments must keep their guest for records and refunds, so foreign keys to users use `PROTECT`. |

*Branching and review:* [Branching strategy, pull-request practice, commit count and average PR size.] *Planned:* short-lived feature branches off `main`, one pull request per backlog item, CI required before merge.

### A.12 Deployment, operations and sample data (½ page)

- **Release process:** GitHub Actions builds the API image and pushes it to ECR. A one-off ECS task runs `migrate`. The service then updates by rolling deploy. The Vue build syncs to S3, then CloudFront is invalidated.
- **Sample data (DEL-9):** The idempotent `seed_demo_data` command loads 3 room types, 20 rooms, 10 guest accounts, 30 reservations (past, upcoming and cancelled) and 15 payments, including 1 refund and 1 failed payment. [Actual counts loaded.]
- **Monitoring:** CloudWatch Logs for the API and scheduled task. Alarms on ALB 5xx rate, unhealthy tasks, RDS CPU and free storage, and failed hold-release runs.

### A.13 Risks (½ page)

*Response guidance:* At least five risks, each written as "If [cause], then [effect on the Hotel]."

| ID | Risk | Likelihood (L/M/H) | Impact (L/M/H) | Mitigation |
|---|---|---|---|---|
| R1 | If a Stripe webhook is delayed, then a paid reservation stays held and may expire. | M | H | The hold expiry check first asks Stripe for the Payment Intent status. A paid intent confirms the reservation instead of expiring it. |
| R2 | If the hold-release job fails, then rooms stay blocked after holds expire. | M | M | `create_hold` also releases expired holds for the requested room. An alarm fires on a failed run. |
| R3 | If two webhook deliveries arrive together, then a payment could be processed twice. | M | H | `stripeevent_event_id_unique` makes the second insert fail and the handler return 200. |
| R4 | If a refund call to Stripe fails mid-cancellation, then the guest's room is freed but the money is not returned. | L | H | The refund uses an idempotency key and runs before the status change. A failure keeps the reservation active and shows an error. |
| R5 | If a secret leaks into the repository, then Stripe or database access could be exposed. | L | H | Secrets live only in Secrets Manager. CI runs a secret scan. Keys are rotated if one is found. |
| R6 | If SES stays in sandbox mode, then confirmation emails reach only verified addresses. | H | M | Verify demo addresses before the presentation. Show the email in the SES console as backup. |
| R7 | If `ADMIN_EMAIL_DOMAINS` is set in production to a domain the Hotel does not control, then strangers could get Administrator access. | L | H | Only GitHub-verified emails qualify, only at account creation, and never as superuser. Production leaves it empty unless the domain is controlled. Each grant is logged. |
| R8 | If GitHub is down or the OAuth app is misconfigured, then guests cannot sign in with GitHub. | L | M | Email and password sign-in still works. The GitHub button appears only when the app's keys are set. |

### A.14 Assumptions, dependencies and known limitations (½ page)

- **Assumptions:**
  - A1. The platform serves one hotel, in one currency (USD).
  - A2. Taxes and fees are outside scope. Prices are the nightly rate times nights.
  - A3. Check-in and check-out dates are calendar dates in the hotel's time zone, with no minimum stay.
  - A4. GitHub is the only outside sign-in provider. Email and password sign-in is also offered.
  - A5. Stripe runs in test mode only.
- **Dependencies:**
  - D1. A Stripe test account and webhook endpoint.
  - D2. A GitHub OAuth app, owned by the FieldSight-G3 organization, whose callback URL is `https://<live domain>/api/accounts/github/login/callback/`.
  - D3. A domain name and ACM certificate for HTTPS.
  - D4. SES sandbox access with verified recipient addresses.
- **Known limitations:** [Anything not working on the deployed site, with the plan to close it. Fill in at submission.]

### A.15 Glossary (not counted)

| Term | Definition |
|---|---|
| ACM | AWS Certificate Manager. Issues the HTTPS certificate. |
| ALB | Application Load Balancer. Receives HTTPS traffic and forwards it to the API. |
| CSRF | Cross-site request forgery. An attack that makes a signed-in browser send an unwanted request. |
| ERD | Entity-relationship diagram. |
| Exclusion constraint | A PostgreSQL rule that rejects a row if it conflicts with an existing row, for example overlapping date ranges for one room. |
| Hold | A temporary claim on a room while payment is pending. It lasts 15 minutes. |
| Idempotency key | A unique value that makes a repeated request produce one result instead of two. |
| Payment Intent | A Stripe object that tracks one payment from creation to success or failure. |
| Payment Element | Stripe's prebuilt payment form. Card data goes from it straight to Stripe. |
| RDS | Amazon Relational Database Service. Hosts PostgreSQL. |
| SES | Amazon Simple Email Service. Sends confirmation emails. |
| Webhook | A call from Stripe to the API that reports a payment event. |

---

## Attachment B: Reference documentation

Design decisions should be consistent with current vendor documentation.

- [Django 5.2 documentation](https://docs.djangoproject.com/en/5.2/) and [PostgreSQL-specific constraints (ExclusionConstraint)](https://docs.djangoproject.com/en/5.2/ref/contrib/postgres/constraints/)
- [Django REST Framework: permissions](https://www.django-rest-framework.org/api-guide/permissions/)
- [django-allauth documentation](https://docs.allauth.org/en/latest/)
- [drf-spectacular documentation](https://drf-spectacular.readthedocs.io/)
- Stripe: [Payment Intents](https://docs.stripe.com/payments/payment-intents), [webhooks](https://docs.stripe.com/webhooks) and [idempotent requests](https://docs.stripe.com/api/idempotent_requests)
- [TanStack Query for Vue](https://tanstack.com/query/latest/docs/framework/vue/overview)
- [AWS Elastic Beanstalk](https://docs.aws.amazon.com/elasticbeanstalk/), [AWS Secrets Manager](https://docs.aws.amazon.com/secretsmanager/) and [Amazon SES](https://docs.aws.amazon.com/ses/) documentation
