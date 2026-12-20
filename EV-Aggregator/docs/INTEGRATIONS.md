# Configure the services

The demo runs without private keys. All settings in this guide belong in the **root `.env` next to `start.ps1`**. Run `-Setup` as described in [Database setup](DATABASE.md) to create it. Edit in VS Code, save and restart the launcher. Existing process variables override file values. The root file overrides the legacy `backend/.env` for matching settings. Keep a single private file to avoid conflicts.

Do not send credentials in chat or expose them as `VITE_` variables. Leave the web app on the relative path `/api/v1`. The backend handles all provider requests except the hosted checkout widget, public map tiles and any external directions link. Before sharing the project, check `git status --short` and `git check-ignore -v .env supabase-ca.crt`. Revoke and replace credentials previously shared in archives. Replace any old application secrets to invalidate earlier sessions.

## What to choose

| Service and purpose | Keys or settings in root .env | Where to get access and development options | Behaviour without configuration and how to check |
|---|---|---|---|
| PostgreSQL shared storage, required outside demo | `DIRECT_URL`, `DB_SSL_CA_FILE`, `DB_SSL_VERIFY=true` | [Supabase project](https://supabase.com/dashboard) → Connect and Database SSL certificate. A development plan or a disposable local PostgreSQL instance is suitable. | `-Demo` uses an independent SQLite file. `-Check` must report all expected tables before normal startup. Check persistence after restart. Supabase client keys are unnecessary for this SQL connection. |
| Session signing and CSRF protection, required outside demo | `JWT_SECRET_KEY` and `CSRF_SECRET_KEY` | Generated separately on the machine by `-Setup` at no charge. Never reuse or publish them. | Demo uses temporary per-process keys. Check sign-in, refresh, a form submission and logout. Production refuses missing or short keys. |
| OpenStreetMap background, optional network layer | No key | [OpenStreetMap tile usage policy](https://operations.osmfoundation.org/policies/tiles/). Use normal interactive volumes only and retain attribution. | A blocked tile server can leave a blank map layer. Check the base map independently of the routing result. Use a compliant tile service for larger deployments. |
| Place suggestions, reverse lookup and driving directions, required for online in-app navigation | `GEOAPIFY_API_KEY` | Create a project at [Geoapify](https://myprojects.geoapify.com/). A limited free tier is available. Check quotas for autocomplete, geocoding and routing. | Manual pins, coordinates and matching station names remain available. Use the external directions link with internet. Check `map_configured` and the live tests in [Testing](TESTING.md). |
| Optional generative explanations | `LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL`, `LLM_BASE_URL` | [Google AI Studio](https://aistudio.google.com/apikey) for Gemini. Free model access depends on account, availability and quotas. Local retrieval requires no subscription. | The local assistant returns template and retrieval answers. Check `llm_configured` and `mode_used` on a supported topic. |
| Optional test checkout, required for Razorpay sandbox tests | `RAZORPAY_TEST_MODE`, `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET` | [Razorpay dashboard](https://dashboard.razorpay.com/) in Test Mode. Use sandbox instruments only. Create an independent webhook secret. | With test mode off, development offers simulated checkout. Production disables simulation. Incomplete test credentials do not authorize a charge. Check `razorpay_test_mode` then run the sandbox checklist. |
| Account verification and password recovery mail, required to receive links | `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_IMPLICIT_TLS`, `FRONTEND_URL` | Get SMTP details from an authorized mail provider or use a sandbox inbox such as [Mailtrap](https://mailtrap.io/). A local test SMTP service supporting trusted TLS is another option. | No external email is delivered without configuration. Check `mail_configured`, receipt in a test inbox, single use and expiry. |

The booleans at [API status](http://localhost:5173/api/v1/status) indicate that settings are present. Only a successful request verifies the provider. `-Demo` and `-BrowserTest` disable external LLM responses, mail delivery and Razorpay. A configured map key works in demo. Use normal mode against an approved development database for the other provider checks. Always verify current provider terms and quotas before use.

## Location data

The backend handles authenticated requests to `/api/v1/places/search`, `/reverse` and `/route` under the same places prefix. The first uses [autocomplete](https://apidocs.geoapify.com/docs/geocoding/address-autocomplete/) with India filtering and a nearby bias. Driving routes use the [routing API](https://apidocs.geoapify.com/docs/routing/). No public Nominatim autocomplete is used. Selecting a registered station before address access is granted gives an approximate private pin. Use the booking's Directions action after acceptance for an exact destination.

Search text and relevant coordinates reach the map provider. Map tiles reveal the viewed area to the tile service. Opening external directions sends both locations to the external site. Use public landmarks for tests. Do not enable HTTP client request logging that could record key-bearing provider URLs or precise locations.

## Assistant

Set `LLM_PROVIDER=gemini` and the private key. Set `LLM_MODEL` to a Gemini model enabled in AI Studio for chat completions. Replace the template's OpenAI model name. Leave `LLM_BASE_URL` empty for the built-in [Gemini compatibility endpoint](https://ai.google.dev/gemini-api/docs/openai). For another supported setup, choose `LLM_PROVIDER=openai` with that provider's model and key. Only configure a custom HTTPS endpoint if it is trusted to receive the credential and public excerpts.

The app stores conversations in the database. Its external request uses specific allowlisted EV question terms, topic labels and up to two excerpts from `backend/knowledge_base`. Keep that folder public and educational. Never put identity documents or secrets there. Account data and GPS are handled locally. Ask about connector types and inspect the assistant response for `mode_used=llm_rag`. Ask about a booking to check the signed-in user's local context. Test English, Kannada and Hindi. If no passage supports the question, expect `no_evidence`. If the provider is unavailable but the guide matches, expect `local_rag_fallback`. Check any AI explanation against the station, booking or receipt before using it.

Default `RAG_EMBEDDINGS=offline` uses local feature hashing with ChromaDB. Semantic vectors are optional. In the root after setup, run the following and set `RAG_EMBEDDINGS=semantic` with `EMBEDDING_MODEL=all-MiniLM-L6-v2`. Allow time and disk space for a separate model download. Verify its collection and retrieval before relying on it.

```powershell
.\backend\venv\Scripts\python.exe -m pip install -r .\backend\requirements-semantic.txt
```

## Test checkout

1. Use `RAZORPAY_TEST_MODE=true` and a test key ID beginning with `rzp_test_`. Set the key secret and the webhook secret independently. Enable automatic capture for the test account. Never configure live credentials.
2. On an approved HTTPS staging host, configure the test webhook to point to `/api/v1/payments/razorpay/webhook`. Forward the original request body and signature header. Subscribe to `payment.captured`, `order.paid`, `refund.processed` and `refund.failed`. A public provider cannot call localhost. Do not expose the demo or development server to the internet.
3. Follow [Razorpay web checkout](https://razorpay.com/docs/payments/payment-gateway/web-integration/standard/) and [webhook guidance](https://razorpay.com/docs/webhooks/). Complete a synthetic charging session. Cancel the first checkout and retry using sandbox details. Check the provider dashboard, the captured amount in paise, the application's receipt and exactly one host earning. The browser receives the test key ID for Checkout. The signing secrets stay on the server.
4. Replay a test event and confirm totals do not double. Process a test refund through the admin workflow and check pending and final states, earnings reversal and transaction history. Never use a real instrument.

## Email

Set `SMTP_IMPLICIT_TLS=false` for STARTTLS, usually on port 587, or `true` for implicit TLS, usually on 465. Use the provider's actual port and a verified sender. Set `FRONTEND_URL` to the accessible frontend origin, without a trailing path. Match it in `BACKEND_CORS_ORIGINS` using a JSON array. Use HTTPS in staging. Check registration, the verification link and forgot-password from a second browser profile. A used reset link must fail on reuse. Keep links out of screenshots, logs and support tickets.
