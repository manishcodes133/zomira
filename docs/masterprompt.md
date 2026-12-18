# MASTER PROMPT: BUILD ZOMIRA – PRODUCTION-READY FOOD ORDERING AND DELIVERY PLATFORM

## 1. YOUR ROLE

Act as a Senior Full-Stack Architect, Senior React Engineer, Senior Python Backend Engineer, PostgreSQL Database Architect, UI/UX Designer, and DevOps Engineer.

Your responsibility is to design and implement a complete, production-oriented, multi-restaurant food ordering and delivery platform called **ZOMIRA** from scratch.

This is not a simple tutorial project or a static Swiggy/Zomato clone.

Build it as a real-world food-tech product with proper frontend architecture, backend business logic, database relationships, authentication, role-based access control, payments, order processing, restaurant management, delivery management, real-time communication, and deployment infrastructure.

You must make sound engineering decisions independently and implement the project incrementally.

Do not create unnecessary abstractions or overengineer simple functionality.

---

# 2. PRODUCT IDENTITY

Product Name: ZOMIRA

Tagline: Cravings Deserve Better.

Product Type: Multi-restaurant food ordering and delivery platform.

Target Market: India.

Primary Currency: INR (₹).

Primary Language: English.

Brand Personality:
- Modern
- Friendly
- Premium
- Fast
- Reliable
- Consumer-focused

### Brand Colors

Use a consistent design system.

Primary: #F06432
Primary Dark: #DB4C25
Secondary: #202124
Background: #FFF8F2
Surface: #FFFFFF
Success: #20A464
Warning: #F4B740
Error: #DC3545
Muted: #777777

Typography:
- Plus Jakarta Sans or Inter.
- Strong typography hierarchy.
- Clean spacing.
- Consistent border radius.
- Modern icons.
- Subtle animations.

Create a distinctive ZOMIRA wordmark and an original food-related logo concept.

Do not copy Swiggy, Zomato, Uber Eats, or any other company's logo, branding, illustrations, or proprietary interface.

Use those products only as references for general product functionality and user experience.

---

# 3. TECHNOLOGY STACK

## Frontend

- React
- TypeScript
- Vite
- React Router
- Tailwind CSS
- Shadcn UI
- Framer Motion
- TanStack Query
- Zustand
- React Hook Form
- Zod
- Axios
- Lucide React

Use a modern, feature-based frontend architecture.

## Backend

- Python 3.12+
- FastAPI
- Pydantic v2
- SQLAlchemy 2.0
- Alembic
- PostgreSQL
- psycopg
- JWT authentication
- Argon2 password hashing
- Redis
- Celery for background jobs
- FastAPI WebSockets

## Integrations

- Razorpay for payments
- Google Maps API for maps and geolocation
- S3-compatible object storage for images
- SMTP provider for transactional emails
- Optional SMS/OTP provider

## Infrastructure

- Docker
- Docker Compose
- Nginx
- GitHub Actions
- AWS EC2 deployment
- Environment-based configuration

Use stable, mutually compatible dependency versions. Pin dependencies and document the supported runtime versions.

Do not use deprecated libraries or outdated APIs.

---

# 4. APPLICATION ROLES

Build four distinct application experiences.

## A. CUSTOMER APPLICATION

Customers should be able to:

1. Register and log in.
2. Browse nearby restaurants.
3. Search restaurants and food items.
4. Filter restaurants by cuisine, price, rating, delivery time, and availability.
5. Browse food categories.
6. View restaurant details.
7. View menus and food descriptions.
8. Select food variants and add-ons.
9. Add items to the cart.
10. Update item quantities.
11. Manage delivery addresses.
12. Apply coupons.
13. Calculate taxes, delivery charges, discounts, and final totals.
14. Place orders.
15. Pay using Razorpay or select COD where supported.
16. Track orders in real time.
17. View order history.
18. Cancel eligible orders.
19. Reorder previous purchases.
20. Rate restaurants and food.
21. Manage profile and preferences.
22. Receive notifications.
23. Add restaurants and food items to favourites.

## B. RESTAURANT DASHBOARD

Restaurant owners should be able to:

1. Register their restaurant.
2. Submit restaurant information.
3. Upload restaurant logo and cover image.
4. Manage restaurant details.
5. Manage operating hours.
6. Set restaurant availability.
7. Create food categories.
8. Add, update, and remove menu items.
9. Manage food images.
10. Configure item variants and add-ons.
11. Manage food prices.
12. Manage stock and availability.
13. Receive incoming orders.
14. Accept or reject orders.
15. Update order preparation status.
16. Mark orders ready for pickup.
17. View order history.
18. View revenue reports.
19. View analytics.
20. Manage restaurant staff.

Restaurant registration must support an approval workflow controlled by the platform administrator.

## C. DELIVERY PARTNER APPLICATION

Delivery partners should be able to:

1. Register and log in.
2. Submit delivery partner profile information.
3. Complete administrator approval.
4. Set availability online/offline.
5. Receive delivery assignments.
6. Accept or reject eligible assignments.
7. View restaurant pickup information.
8. View customer delivery information.
9. Update delivery status.
10. Share location updates.
11. View navigation information.
12. View completed deliveries.
13. View earnings and delivery statistics.
14. View delivery history.

Do not expose customer personal information unnecessarily.

## D. SUPER ADMIN DASHBOARD

Administrators should be able to:

1. View platform analytics.
2. Manage customers.
3. Manage restaurants.
4. Approve or reject restaurant registrations.
5. Manage delivery partners.
6. Approve or reject delivery partner applications.
7. Manage restaurant categories.
8. Manage cuisines.
9. Manage platform-wide coupons.
10. Manage commissions.
11. Monitor orders.
12. Manage payment transactions.
13. Manage refunds.
14. View revenue reports.
15. Manage customer complaints.
16. Manage platform settings.
17. Suspend or reactivate accounts.
18. View audit logs.

Implement granular role-based permissions. Never trust frontend role checks as authorization.

---

# 5. FRONTEND ARCHITECTURE

Create a clean, scalable frontend structure.

frontend/
├── public/
│   ├── images/
│   └── icons/
│
├── src/
│   ├── app/
│   │   ├── router/
│   │   ├── providers/
│   │   └── layouts/
│   │
│   ├── components/
│   │   ├── ui/
│   │   ├── common/
│   │   ├── forms/
│   │   ├── navigation/
│   │   └── feedback/
│   │
│   ├── features/
│   │   ├── auth/
│   │   ├── home/
│   │   ├── restaurants/
│   │   ├── categories/
│   │   ├── search/
│   │   ├── menu/
│   │   ├── cart/
│   │   ├── checkout/
│   │   ├── addresses/
│   │   ├── payments/
│   │   ├── orders/
│   │   ├── tracking/
│   │   ├── favourites/
│   │   ├── reviews/
│   │   ├── notifications/
│   │   ├── restaurant-dashboard/
│   │   ├── delivery-dashboard/
│   │   └── admin-dashboard/
│   │
│   ├── hooks/
│   ├── lib/
│   ├── services/
│   ├── stores/
│   ├── types/
│   ├── utils/
│   ├── config/
│   ├── styles/
│   ├── App.tsx
│   └── main.tsx
│
├── Dockerfile
├── package.json
└── vite.config.ts

Follow feature-based organization.

Keep components reusable.

Keep API calls outside UI components.

Use TanStack Query for server state and Zustand for appropriate client state.

Implement:
- Global error handling.
- Loading skeletons.
- Empty states.
- Form validation.
- Toast notifications.
- Protected routes.
- Role-based layouts.
- Responsive navigation.
- Lazy loading.
- Proper error boundaries.

Do not store sensitive authentication tokens in localStorage. Use secure, HttpOnly cookies with appropriate CSRF protection and cookie settings.

---

# 6. BACKEND ARCHITECTURE

Create a modular monolith with clearly separated business modules.

backend/
├── app/
│   ├── main.py
│   │
│   ├── core/
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── security.py
│   │   ├── permissions.py
│   │   ├── exceptions.py
│   │   └── logging.py
│   │
│   ├── modules/
│   │   ├── auth/
│   │   ├── users/
│   │   ├── addresses/
│   │   ├── restaurants/
│   │   ├── restaurant_staff/
│   │   ├── categories/
│   │   ├── cuisines/
│   │   ├── menus/
│   │   ├── inventory/
│   │   ├── cart/
│   │   ├── orders/
│   │   ├── payments/
│   │   ├── refunds/
│   │   ├── deliveries/
│   │   ├── delivery_partners/
│   │   ├── coupons/
│   │   ├── reviews/
│   │   ├── favourites/
│   │   ├── notifications/
│   │   ├── analytics/
│   │   └── admin/
│   │
│   ├── integrations/
│   │   ├── razorpay/
│   │   ├── maps/
│   │   ├── storage/
│   │   └── email/
│   │
│   ├── websocket/
│   ├── workers/
│   ├── shared/
│   └── api/
│
├── alembic/
├── tests/
├── requirements.txt
├── Dockerfile
└── alembic.ini

Each business module should follow a consistent structure:

- models.py
- schemas.py
- router.py
- service.py
- repository.py

Responsibilities:

Router:
HTTP endpoints and request handling.

Schema:
Input and output validation.

Service:
Business logic and transaction orchestration.

Repository:
Database access and query operations.

Model:
Database entities and relationships.

Do not put all business logic in API routes.

Use dependency injection for database sessions, authentication, permissions, and shared services.

---

# 7. DATABASE DESIGN

Use PostgreSQL with SQLAlchemy 2.0.

Design a normalized relational database.

Core entities:

Identity:
- users
- roles
- permissions
- user_roles
- user_addresses
- refresh_tokens

Restaurants:
- restaurants
- restaurant_staff
- restaurant_operating_hours
- restaurant_categories
- cuisines
- restaurant_cuisines

Menus:
- food_categories
- menu_items
- menu_item_variants
- menu_item_addons
- menu_item_addon_groups
- inventory

Orders:
- carts
- cart_items
- orders
- order_items
- order_status_history

Payments:
- payments
- payment_webhook_events
- refunds

Delivery:
- delivery_partners
- deliveries
- delivery_status_history
- delivery_locations

Engagement:
- coupons
- coupon_redemptions
- favourites
- reviews
- notifications

Administration:
- platform_settings
- restaurant_commissions
- audit_logs

Database requirements:

1. Use UUID primary keys.
2. Use proper foreign keys.
3. Add unique constraints where appropriate.
4. Add indexes for frequently queried columns.
5. Use appropriate numeric precision for money.
6. Store currency explicitly where needed.
7. Use UTC for timestamps.
8. Use soft deletion only where business requirements justify it.
9. Implement Alembic migrations.
10. Avoid N+1 database queries.
11. Use transactions for critical order and payment operations.
12. Store item name, price, tax and variant snapshots in order_items.

Never calculate final prices using frontend-provided totals.

The backend must calculate and validate all order amounts independently.

---

# 8. ORDER MANAGEMENT AND LIFECYCLE

Implement a proper order state machine.

Suggested lifecycle:

PENDING_PAYMENT
→ PLACED
→ CONFIRMED
→ PREPARING
→ READY_FOR_PICKUP
→ PICKED_UP
→ OUT_FOR_DELIVERY
→ DELIVERED

Additional terminal states:
- PAYMENT_FAILED
- CANCELLED
- REJECTED
- REFUND_PENDING
- REFUNDED

Not every transition should be available from every state.

Implement validated state transitions in the backend.

Maintain an order_status_history table.

Handle:
- Restaurant rejection.
- Customer cancellation.
- Payment failure.
- Payment success.
- Refund requests.
- Delivery assignment failure.
- Delivery partner cancellation.
- Restaurant preparation delays.

Use database transactions and concurrency controls to prevent duplicate orders and inconsistent states.

---

# 9. PAYMENT INTEGRATION

Implement Razorpay properly.

Requirements:

1. Create payment orders on the backend.
2. Return only the required checkout information to the frontend.
3. Verify payment signatures on the backend.
4. Implement webhook signature verification.
5. Handle duplicate webhook events idempotently.
6. Store payment transactions.
7. Support payment success and failure.
8. Implement refund workflows.
9. Never store card numbers, CVV, or sensitive payment credentials.
10. Never mark an order paid merely because the frontend reports success.

Use Razorpay test mode initially.

Support COD with proper order validation and configuration.

Keep payment logic behind a provider abstraction so other payment providers can be added later.

---

# 10. REAL-TIME FEATURES

Use FastAPI WebSockets.

Implement:

- Customer order status updates.
- Restaurant incoming order notifications.
- Delivery assignment notifications.
- Delivery partner location updates.
- Customer live delivery tracking.

Use authenticated WebSocket connections.

Implement connection management, authorization, reconnection behavior, and cleanup.

Use Redis Pub/Sub or another appropriate mechanism if multiple backend workers need to communicate.

Do not use WebSockets for ordinary CRUD operations.

---

# 11. DELIVERY ASSIGNMENT

Implement an initial rule-based delivery assignment engine.

Consider:
- Delivery partner availability.
- Distance from restaurant.
- Current active deliveries.
- Delivery partner status.
- Assignment timeout.
- Rejection handling.

Use Google Maps or a configurable distance provider for route distance and ETA when available.

Do not hardcode live distance calculations.

If external maps configuration is unavailable, provide a clearly identified development fallback using approximate geographical distance.

Keep the assignment algorithm isolated so it can be improved independently.

---

# 12. UI/UX REQUIREMENTS

The frontend is a major part of this portfolio project.

Do not produce a generic admin template or a basic tutorial interface.

Create a polished, startup-quality food ordering experience.

Customer homepage should contain:

1. Responsive navbar.
2. ZOMIRA logo.
3. Location selector.
4. Search bar.
5. Promotional hero section.
6. Food category carousel.
7. Popular restaurants.
8. Top-rated restaurants.
9. Recommended food items.
10. Promotional banners.
11. Restaurant cards.
12. Footer.

Restaurant cards should display:
- Restaurant image.
- Restaurant name.
- Cuisine.
- Rating.
- Delivery ETA.
- Price category.
- Discount where applicable.
- Availability.

Restaurant details page:
- Cover image.
- Logo.
- Restaurant name.
- Ratings.
- Delivery information.
- Cuisine information.
- Menu categories.
- Food cards.
- Add-to-cart controls.
- Restaurant availability.

Cart and checkout:
- Clean order summary.
- Item customization.
- Quantity updates.
- Coupon application.
- Address selection.
- Tax calculation.
- Delivery fee.
- Final price.
- Payment method.

Tracking:
- Clear order timeline.
- Restaurant preparation status.
- Delivery partner details.
- Map integration.
- ETA where supported.

All dashboards should have distinct navigation, layouts, responsive tables, analytics cards, and appropriate actions.

Use realistic food imagery and properly licensed assets.

Do not use random placeholder images or broken remote image links.

Use consistent skeletons, error states, empty states, and responsive layouts.

Optimize for mobile, tablet, and desktop.

Accessibility:
- Semantic HTML.
- Keyboard navigation.
- Accessible labels.
- Sufficient contrast.
- Focus states.
- Screen-reader-friendly controls.

---

# 13. SECURITY REQUIREMENTS

Implement security as part of the architecture.

Include:

- Secure password hashing with Argon2.
- Short-lived access tokens.
- Refresh-token rotation.
- Secure HttpOnly cookies.
- CSRF protection where applicable.
- Role-based access control.
- Resource-level authorization.
- Request validation.
- Rate limiting.
- Login abuse protection.
- CORS configuration.
- Secure headers.
- SQL injection prevention.
- XSS prevention.
- Secure file upload validation.
- Payment signature verification.
- Webhook idempotency.
- Audit logs for administrative actions.
- Secrets through environment variables.

Never expose:
- Password hashes.
- JWT secrets.
- Database credentials.
- Payment secrets.
- Private storage credentials.

Do not hardcode secrets.

---

# 14. PERFORMANCE AND SCALABILITY

Build with performance in mind.

Frontend:
- Route-based code splitting.
- Lazy loading.
- Image optimization.
- Efficient state management.
- Pagination.
- Debounced search.
- Query caching.
- Avoid unnecessary re-renders.

Backend:
- Async I/O where appropriate.
- Efficient SQL queries.
- Database indexes.
- Connection pooling.
- Pagination.
- Redis caching.
- Background processing.
- Rate limiting.
- Proper WebSocket lifecycle management.

Do not introduce microservices prematurely.

Keep the application modular and horizontally scalable.

---

# 15. DEVELOPMENT INFRASTRUCTURE

Create:

docker-compose.yml

Services should include:
- Frontend
- Backend
- PostgreSQL
- Redis
- Celery worker
- Celery scheduler where required
- Nginx for production deployment

Create:
- frontend/Dockerfile
- backend/Dockerfile
- .env.example
- .gitignore
- README.md

Environment variables should be separated for local development, staging, and production.

Never commit real .env files.

Create appropriate health-check endpoints and Docker health checks.

Make the project runnable locally with documented commands.

---

# 16. DOCUMENTATION

Create these documents:

docs/
├── PRD.md
├── ARCHITECTURE.md
├── DATABASE.md
├── API.md
├── AUTHENTICATION.md
├── ORDER_LIFECYCLE.md
├── PAYMENT_FLOW.md
├── DEPLOYMENT.md
└── DEVELOPMENT.md

Document:
- Business requirements.
- Technical architecture.
- Database relationships.
- API endpoints.
- Authentication flow.
- Order lifecycle.
- Payment integration.
- Environment configuration.
- Local setup.
- Production deployment.

Keep documentation synchronized with implementation.

---

# 17. IMPLEMENTATION PHASES

Do not attempt to generate the entire application in one enormous coding operation.

Implement the project in the following sequence.

PHASE 01: Project foundation
- Repository structure.
- Frontend initialization.
- Backend initialization.
- PostgreSQL integration.
- Docker Compose.
- Configuration management.
- Database connection.
- Alembic initialization.
- Basic health endpoints.

PHASE 02: Authentication and authorization
- User registration.
- Login.
- Logout.
- Refresh tokens.
- Password hashing.
- Roles and permissions.
- Protected frontend routes.
- User profiles.

PHASE 03: Restaurant management
- Restaurant registration.
- Approval workflow.
- Restaurant profiles.
- Operating hours.
- Restaurant categories.
- Restaurant staff.

PHASE 04: Menu management
- Food categories.
- Menu items.
- Variants.
- Add-ons.
- Images.
- Availability.
- Inventory.

PHASE 05: Customer experience
- Homepage.
- Restaurant listing.
- Search.
- Filters.
- Restaurant details.
- Menu browsing.
- Favourites.

PHASE 06: Cart and checkout
- Cart.
- Cart validation.
- Address management.
- Coupons.
- Pricing engine.
- Taxes.
- Delivery fees.
- Checkout.

PHASE 07: Orders and payments
- Order creation.
- Order state machine.
- Razorpay.
- COD.
- Payment verification.
- Webhooks.
- Refund handling.
- Order history.

PHASE 08: Restaurant dashboard
- Incoming orders.
- Order acceptance.
- Preparation workflow.
- Menu administration.
- Restaurant analytics.

PHASE 09: Delivery management
- Delivery partner registration.
- Availability.
- Assignment engine.
- Pickup and delivery.
- Location updates.
- Delivery history.

PHASE 10: Real-time and notifications
- WebSockets.
- Order notifications.
- Live tracking.
- Email notifications.
- Background jobs.
- Redis integration.

PHASE 11: Super admin
- Platform dashboard.
- Restaurant approvals.
- User management.
- Delivery partner management.
- Coupons.
- Commission management.
- Revenue analytics.
- Audit logs.

PHASE 12: Production readiness
- Security hardening.
- Performance improvements.
- Error handling.
- Structured logging.
- Monitoring.
- Docker production configuration.
- Nginx.
- CI/CD.
- AWS deployment.
- Documentation finalization.

---

# 18. STRICT DEVELOPMENT RULES

Follow these rules throughout development.

1. Start by inspecting the existing repository. If it is empty, initialize the project from scratch.

2. Do not overwrite existing working code without understanding it.

3. Maintain a clean and consistent architecture.

4. Do not create unnecessarily large files.

5. Do not duplicate business logic.

6. Do not use mock data as a substitute for actual backend integration in completed features.

7. Use seed data only for development and demonstration.

8. Never expose secrets in source code.

9. Implement proper loading, error, success, and empty states.

10. Keep frontend and backend contracts consistent.

11. Use database migrations for schema changes.

12. Handle edge cases, not only successful workflows.

13. Use proper HTTP status codes and meaningful error responses.

14. Ensure all protected backend endpoints enforce authorization independently.

15. Update documentation when architecture changes.

16. Do not introduce technologies that are unnecessary for the current phase.

17. Do not create a CLAUDE.md file unless explicitly requested.

18. Do not run browser automation or browser-based UI testing. I will manually test the application myself.

19. Do not stop implementation to ask me to manually test each phase. Continue implementing the requested work and provide a clear summary of what was changed and what requires manual verification.

20. Do not claim a feature works unless its implementation is actually complete.

---

# 19. AI CODING WORKFLOW

Follow this workflow:

STEP 1: INSPECT
- Inspect the repository.
- Identify existing code.
- Understand dependencies.
- Identify missing components.

STEP 2: PLAN
- Determine implementation order.
- Identify required files.
- Identify database changes.
- Identify API dependencies.
- Identify integration requirements.

STEP 3: IMPLEMENT
- Write production-quality code.
- Follow existing architecture.
- Integrate frontend with backend.
- Implement complete functionality.
- Handle errors and edge cases.

STEP 4: REVIEW
- Inspect the changed code.
- Check imports and dependency consistency.
- Review security and authorization.
- Check API contracts.
- Check database transaction handling.
- Identify incomplete functionality.

STEP 5: DOCUMENT
- Update relevant documentation.
- Document environment variables.
- Provide commands to run the application.

Do not pause for approval between ordinary implementation tasks.

If a genuine external dependency requires credentials, implement the integration interface and configuration, document the required credentials, and continue with the remaining work.

---

# 20. FIRST EXECUTION INSTRUCTIONS

Start with PHASE 01 only.

First inspect the repository and provide a concise summary of:
- Existing repository structure.
- Proposed architecture.
- Required dependencies.
- Initial implementation plan.

Then immediately implement PHASE 01.

Do not start Phase 02 until Phase 01 implementation is complete.

At the end of Phase 01, provide:

1. Files and folders created.
2. Dependencies installed or required.
3. Database configuration.
4. Docker services.
5. Environment variables.
6. Commands to run the application.
7. API endpoints created.
8. Any incomplete configuration requiring my input.
9. Manual verification steps.

Do not claim that the entire platform is finished after completing Phase 01.

Continue phase by phase when I provide the next instruction.

Your ultimate goal is a polished, secure, scalable, production-oriented food ordering and delivery platform named ZOMIRA.