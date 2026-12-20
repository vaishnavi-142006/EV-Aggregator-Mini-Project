FROM node:24-bookworm-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
COPY pwa/public/ ./public/
RUN sed -i '/<head>/a\    <link rel="manifest" href="/manifest.webmanifest" />\n    <meta name="theme-color" content="#065f46" />\n    <link rel="icon" href="/ev-192.png" />\n    <script defer src="/pwa-register.js"></script>' index.html \
    && npm run build && test -s dist/manifest.webmanifest && grep -q '/manifest.webmanifest' dist/index.html

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 APP_ENV=production COOKIE_SECURE=true ENABLE_DEMO_LOGIN=false DEBUG=false ANONYMIZED_TELEMETRY=false
WORKDIR /srv/backend
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates libgomp1 && rm -rf /var/lib/apt/lists/* && useradd -m evapp
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app/ ./app/
COPY backend/knowledge_base/ ./knowledge_base/
COPY pwa/serve.py ./
COPY --from=web /web/dist/ /srv/site/
COPY pwa/public/ /srv/site/
RUN chown -R evapp:evapp /srv/backend
USER evapp
CMD ["sh","-c","exec python -m uvicorn serve:app --host 0.0.0.0 --port ${PORT:-10000}"]
