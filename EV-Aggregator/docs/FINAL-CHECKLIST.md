# EV Aggregator · BCS586 acceptance checklist

## Demonstration

| Check | Expected result |
|---|---|
| Register a new fictional host. Go to Host Verification. | Safety and consent boxes start empty. The form requests a fictional identity PDF or image and a separate sample charging-point image. Do not use real ID documents. |
| Confirm the safety items. Attach two different files. | A dedicated circuit, earthing, overcurrent protection, earth-leakage protection, a weather-rated cable and enclosure are all required. An extinguisher is optional. If an upload fails, complete it under Verification History. |
| Sign in as admin. Open Host Verification Applications. | Missing evidence blocks approval. Download and check the latest identity and charger image. Confirm both checkboxes. Approve or reject the application with remarks. The server records the reviewed file IDs. This academic check is not electrical certification. |
| Search Find Chargers with 22 kW minimum, then switch to Map. | Lower-powered stations disappear on both views. A 22 kW station qualifies at 22 and disappears at 23. Clear the field to see all powers. |
| Check badges and enable Verified Hosts Only. | Fictional stations have a Demo Station label and a D marker. The verified-only filter excludes them. A demo-only database may have no results. |
| Ask “What is the difference between Type 2 and CCS2?” | The assistant gives the relevant guide. Expand the source to read the evidence. |
| Ask “What is the warranty on an imported e-bike?” | It explains that the guides contain no answer and shows no unrelated citations. |
| Use an accepted booking, simulate charging, stop and pay. | A receipt is available. The host sees earnings. Both people can submit one review for the paid booking. |
| Open the host forecast and pricing pages. | The chart identifies generated or historical data. Training uses earlier hours and evaluation uses later hours. Compare MAE and RMSE to the hourly baseline. Lower is better. The demo cannot establish real-world accuracy. |

## Connected services

- Run the normal launcher without `-Demo`. For Gemini, try a connector question and look for **AI with verified guides**. The offline answer shows **Local guide**. The app sends approved EV terms and relevant public passages. Account data stays local. English guides can appear when translation is unavailable.
- Verify the payment inside Razorpay **Test Mode** and compare the amount to the app receipt. See [Integration instructions](INTEGRATIONS.md) for signed webhooks. A public webhook requires a reachable HTTPS endpoint. Never send live funds.
- Request a fresh password email. If the address begins with localhost, open it on the computer running the app. Alternatively, choose **Enter reset code** on that computer and privately copy the one-time code from the email. It expires in 30 minutes. Confirm the new password works and the used link fails.
- For a phone-accessible link, configure a reachable HTTPS frontend with the API and WebSocket routes proxied to this backend. Set `FRONTEND_URL` to that origin and add it to `BACKEND_CORS_ORIGINS`. Restart and request a fresh email. The optional launcher argument `-FrontendUrl` overrides the link origin for one run. It does not host a website. Never expose demo access publicly.
- Check locality search with two distinct neighbourhoods. Confirm the road route and station pins, then swap endpoints.

## Report and presentation

Use **EV Aggregator** consistently. For Figure 3, use the first diagram in [Architecture](ARCHITECTURE.md). React and TypeScript use a FastAPI backend for the core app and AI functions. SQLAlchemy connects to SQLite or PostgreSQL. Prisma manages the PostgreSQL schema. Node.js supports build tools. ChromaDB retrieves educational content. Leaflet shows OpenStreetMap tiles. Geoapify supports place search and directions. Identify simulated readings, model data and test payments clearly.
