# Source change inventory

> **2.1.0** · Explicit host safety declarations, two evidence files per approval, improved guide retrieval, power filtering, demo labels, updated password recovery and expanded tests. See [the checklist](FINAL-CHECKLIST.md).

Compared with the supplied source, ignoring CRLF versus LF. Machine-specific installs, certificates, credentials, local databases, model caches, uploads and build products are excluded. The original archive remains unchanged. Environment templates contain placeholders only.

## Added (16)

- `backend/app/routers/places.py`
- `backend/app/services/mail.py`
- `backend/app/services/maintenance.py`
- `backend/app/services/timing.py`
- `backend/requirements-semantic.txt`
- `backend/scripts/configure.py`
- `backend/scripts/doctor.py`
- `backend/tests/test_integrations.py`
- `database/review-existing.sql`
- `database/secure-public-tables.sql`
- `docs/ARCHITECTURE.md`
- `docs/CHANGES.md`
- `docs/DATABASE.md`
- `docs/INTEGRATIONS.md`
- `docs/TESTING.md`
- `frontend/src/components/Travel.tsx`

## Updated (79)

- `.env.example`
- `.gitignore`
- `PROJECT_PROGRESS.md`
- `README.md`
- `backend/.env.example`
- `backend/app/ai/assistant_service.py`
- `backend/app/ai/tool_registry.py`
- `backend/app/core/config.py`
- `backend/app/core/logging_config.py`
- `backend/app/database/connection.py`
- `backend/app/main.py`
- `backend/app/middleware/security.py`
- `backend/app/ml/demand_model.py`
- `backend/app/ml/synthetic_data.py`
- `backend/app/models/auth.py`
- `backend/app/models/booking.py`
- `backend/app/models/finance.py`
- `backend/app/models/host.py`
- `backend/app/models/station.py`
- `backend/app/models/vehicle.py`
- `backend/app/rag/vector_store.py`
- `backend/app/routers/admin.py`
- `backend/app/routers/assistant.py`
- `backend/app/routers/auth.py`
- `backend/app/routers/bookings.py`
- `backend/app/routers/earnings.py`
- `backend/app/routers/energy.py`
- `backend/app/routers/hosts.py`
- `backend/app/routers/payments.py`
- `backend/app/routers/pricing.py`
- `backend/app/routers/ws.py`
- `backend/app/schemas/booking.py`
- `backend/app/schemas/payment.py`
- `backend/app/schemas/station.py`
- `backend/app/services/auth_service.py`
- `backend/app/services/booking_service.py`
- `backend/app/services/payment_service.py`
- `backend/app/services/pricing_service.py`
- `backend/app/services/recommendation_service.py`
- `backend/app/services/session_service.py`
- `backend/app/services/station_service.py`
- `backend/app/utils/file_upload.py`
- `backend/requirements.txt`
- `backend/scripts/create_admin.py`
- `backend/scripts/seed_demo_data.py`
- `backend/tests/conftest.py`
- `backend/tests/test_sessions_payments_reviews_ai.py`
- `backend/tests/test_stations_bookings_concurrency.py`
- `frontend/package-lock.json`
- `frontend/package.json`
- `frontend/playwright.config.ts`
- `frontend/src/App.tsx`
- `frontend/src/components/EVAssistantWidget.tsx`
- `frontend/src/components/MapView.tsx`
- `frontend/src/components/NotificationBell.tsx`
- `frontend/src/components/StationCard.tsx`
- `frontend/src/context/AuthContext.tsx`
- `frontend/src/context/NotificationContext.tsx`
- `frontend/src/layouts/DashboardLayout.tsx`
- `frontend/src/pages/AuthPages.tsx`
- `frontend/src/pages/admin/AdminPages.tsx`
- `frontend/src/pages/host/HostChargersPage.tsx`
- `frontend/src/pages/host/HostEarningsAndPricingPage.tsx`
- `frontend/src/pages/host/HostMLAndEnergyPage.tsx`
- `frontend/src/pages/user/ActiveSessionPage.tsx`
- `frontend/src/pages/user/BookingPage.tsx`
- `frontend/src/pages/user/MyBookingsPage.tsx`
- `frontend/src/pages/user/PaymentsAndReceiptsPage.tsx`
- `frontend/src/pages/user/RecommendationsPage.tsx`
- `frontend/src/pages/user/StationDiscoveryPage.tsx`
- `frontend/src/services/endpoints.ts`
- `frontend/src/styles/index.css`
- `frontend/src/types/index.ts`
- `frontend/tests/e2e.spec.ts`
- `frontend/vite.config.ts`
- `package-lock.json`
- `package.json`
- `prisma/schema.prisma`
- `start.ps1`

## Preserved

All 155 original source and configuration template files remain, including 76 unchanged files.
