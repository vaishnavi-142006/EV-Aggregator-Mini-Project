# EV Aggregator architecture

## Figure 3. System architecture

```mermaid
flowchart TD
    UI["React and TypeScript · driver, host, admin"] --> Proxy["Vite in development · HTTPS proxy in staging"]
    Proxy -->|"/api/v1 · JSON and cookies"| API["FastAPI · identity and role checks"]
    Proxy -->|"/ws · session and notification updates"| WS["WebSocket manager"]
    API --> Service["Business services"]
    Service --> WS
    Jobs["Maintenance every 60 seconds"] --> Service
    Service --> ORM["SQLAlchemy"]
    ORM -->|Demo| SQLite[("Local SQLite")]
    ORM -->|Shared| PG[("PostgreSQL")]
    Prisma["Prisma schema · approved changes only"] --> PG
    Service --> RAG["Local ChromaDB and authorized account facts"]
    RAG -->|Approved EV terms and guide excerpts| AI["Optional LLM"]
    Service --> Forecast["Demand forecast and pricing"]
    Service --> Providers["Geoapify, SMTP and Razorpay test APIs"]
    UI --> External["OSM tiles and hosted test checkout"]
```

The browser makes same-origin requests. A private root configuration supplies FastAPI and Prisma. Prisma describes the shared schema. The Python application uses SQLAlchemy with pg8000 at runtime. SQLite demonstration files, account data, uploaded files, Chroma collections and local model files have separate locations. A privileged API connection under row-level security must still enforce all authorization and ownership checks.

## Host onboarding and charging

```mermaid
flowchart TD
    Host["Host submits verification"] --> Review{"Administrator review"}
    Review -->|Rejected with remarks| Revise["Correct and resubmit"]
    Revise --> Host
    Review -->|Approved| Station["Confirm pin, hours, price and ports"]
    Driver["Driver selects vehicle and two map points"] --> Road["Search or plan a route without a booking"]
    Road --> Search["Choose compatible station and slot"]
    Station --> Search
    Search --> Capacity{"Connector capacity and schedule valid?"}
    Capacity -->|No| Search
    Capacity -->|Yes| Hold["Pending reservation at locked price"]
    Hold -->|Rejected, cancelled or expired| Release["Release capacity"]
    Hold -->|Host accepts| Allowed["Reveal eligible private destination"]
    Allowed --> Session["Start simulated session"]
    Session --> End["Stop or reach session limit"]
    End --> Bill["Compute final energy and amount on server"]
```

Booking instants are saved in UTC. Operating windows and peak rules use Asia/Kolkata. Overlapping requests use half-open intervals so a slot can start at the previous end time. PostgreSQL locks relevant rows as part of app transactions. SQLite relies on an in-process connector lock and is suitable for a single-process demo. Pending requests expire at the earlier of slot start or the configured timeout. The maintenance task checks expiry, refreshes active sessions and updates eligible opt-in prices. Changes to the listed price leave accepted quotes intact.

## Billing and refunds

```mermaid
flowchart TD
    Bill["Completed session and server amount"] --> Mode{"Configured checkout"}
    Mode -->|Development simulation| Sim["Simulated success or failure"]
    Mode -->|Razorpay sandbox| Order["Create test order"]
    Order --> Checkout["Hosted Checkout"]
    Checkout --> Verify["Verify signature, order, captured amount and state"]
    Hook["Signed test webhook"] --> Verify
    Verify -->|Pending or failed| Retry["Check status or retry"]
    Sim -->|Failure| Retry
    Retry --> Mode
    Verify -->|Captured| Ledger["Record one payment and host earning"]
    Sim -->|Success| Ledger
    Ledger --> Receipt["Receipt and review"]
    Ledger --> Refund["Admin requests refund"]
    Refund -->|Confirmed| Reverse["Update refund and reverse earning"]
```

The simulated branch creates fictional accounting entries. Razorpay uses test credentials and provider-side verification. No live settlement is implemented. Charging power and state of charge come from a simulated adapter. The abstract charger interface is the future connection point for an OCPP implementation.

## Models and estimates

- Compatibility and station eligibility restrict recommendation candidates. The ranking weights are 25% distance, 20% price, 20% availability, 15% speed, 10% rating and 10% renewable energy. A solar preference can add a bonus. Confirm capacity at booking time.
- The Random Forest service forecasts sessions by hour. The historical path uses at least 100 qualifying non-sample bookings and checks the resulting hourly series. The fallback creates 45 days of explicitly synthetic examples. The chronological holdout compares model errors with the training-set mean for each hour. Use the authorized retrain action to evaluate database history. The standalone training script runs the synthetic example.
- Estimated input energy equals delivered energy divided by charging efficiency. Estimated solar use is limited by configured solar capacity and the 09:00–17:00 IST window. Remaining input energy is attributed to the grid. The carbon calculation compares a petrol distance estimate with grid and solar emissions using the configurable coefficients. These estimates are unsuitable for metered billing or carbon reporting.
- A chat request retrieves educational passages and facts authorized for the current role. The optional language model can explain selected public topics. Prices, balances and booking status should be checked against database records.

## Database relationships

These views are generated from the application's 32 mapped tables. Each edge names the child foreign key. A circle denotes an optional relationship and a fork denotes multiple rows. Tables can appear in more than one view. The diagrams show keys and relationships. See `prisma/schema.prisma` for full field definitions, constraints and indexes.

### Accounts and access

```mermaid
erDiagram
    roles {
        integer id PK
    }
    users {
        integer id PK
    }
    user_profiles {
        integer id PK
    }
    vehicles {
        integer id PK
    }
    refresh_tokens {
        integer id PK
    }
    password_reset_tokens {
        integer id PK
    }
    notification_preferences {
        integer id PK
    }
    roles ||--o{ users : "role_id"
    users ||--o| user_profiles : "user_id"
    users ||--o{ vehicles : "user_id"
    users ||--o{ refresh_tokens : "user_id"
    users ||--o{ password_reset_tokens : "user_id"
    users ||--o| notification_preferences : "user_id"
```

### Hosting and catalog

```mermaid
erDiagram
    hosts {
        integer id PK
    }
    host_verifications {
        integer id PK
    }
    verification_documents {
        integer id PK
    }
    charging_stations {
        integer id PK
    }
    charger_connectors {
        integer id PK
    }
    charger_availability {
        integer id PK
    }
    favorites {
        integer id PK
    }
    users ||--o| hosts : "user_id"
    hosts ||--o{ host_verifications : "host_id"
    users |o--o{ host_verifications : "reviewed_by_user_id"
    host_verifications ||--o{ verification_documents : "verification_id"
    hosts ||--o{ charging_stations : "host_id"
    charging_stations ||--o{ charger_connectors : "station_id"
    charging_stations ||--o{ charger_availability : "station_id"
    charging_stations ||--o{ favorites : "station_id"
    users ||--o{ favorites : "user_id"
```

### Bookings and energy

```mermaid
erDiagram
    bookings {
        integer id PK
    }
    reserved_slots {
        integer id PK
    }
    charging_sessions {
        integer id PK
    }
    energy_records {
        integer id PK
    }
    demand_predictions {
        integer id PK
    }
    charger_connectors ||--o{ bookings : "connector_id"
    hosts ||--o{ bookings : "host_id"
    charging_stations ||--o{ bookings : "station_id"
    users ||--o{ bookings : "user_id"
    vehicles ||--o{ bookings : "vehicle_id"
    bookings ||--o| reserved_slots : "booking_id"
    charger_connectors ||--o{ reserved_slots : "connector_id"
    charging_stations ||--o{ reserved_slots : "station_id"
    bookings ||--o| charging_sessions : "booking_id"
    charging_stations ||--o{ charging_sessions : "station_id"
    users ||--o{ charging_sessions : "user_id"
    vehicles ||--o{ charging_sessions : "vehicle_id"
    hosts |o--o{ energy_records : "host_id"
    charging_sessions |o--o{ energy_records : "session_id"
    charging_stations |o--o{ energy_records : "station_id"
    users |o--o{ energy_records : "user_id"
    charging_stations |o--o{ demand_predictions : "station_id"
```

### Payments and tariffs

```mermaid
erDiagram
    payments {
        integer id PK
    }
    host_earnings {
        integer id PK
    }
    refunds {
        integer id PK
    }
    pricing_settings {
        integer id PK
    }
    pricing_history {
        integer id PK
    }
    bookings ||--o| payments : "booking_id"
    hosts ||--o{ payments : "host_id"
    charging_sessions |o--o{ payments : "session_id"
    users ||--o{ payments : "user_id"
    hosts ||--o{ host_earnings : "host_id"
    payments ||--o| host_earnings : "payment_id"
    charging_stations ||--o{ host_earnings : "station_id"
    payments ||--o{ refunds : "payment_id"
    users |o--o{ refunds : "processed_by_user_id"
    hosts ||--o{ pricing_settings : "host_id"
    charging_stations ||--o| pricing_settings : "station_id"
    charging_stations ||--o{ pricing_history : "station_id"
```

### Community and administration

```mermaid
erDiagram
    reviews {
        integer id PK
    }
    support_tickets {
        integer id PK
    }
    notifications {
        integer id PK
    }
    audit_logs {
        integer id PK
    }
    platform_settings {
        integer id PK
    }
    bookings ||--o{ reviews : "booking_id"
    users ||--o{ reviews : "reviewer_user_id"
    charging_stations ||--o{ reviews : "station_id"
    users ||--o{ reviews : "target_user_id"
    users ||--o{ support_tickets : "user_id"
    users ||--o{ notifications : "user_id"
    users |o--o{ audit_logs : "actor_user_id"
```

### Assistant

```mermaid
erDiagram
    conversations {
        integer id PK
    }
    chat_messages {
        integer id PK
    }
    knowledge_documents {
        integer id PK
    }
    users ||--o{ conversations : "user_id"
    conversations ||--o{ chat_messages : "conversation_id"
```
