// Only handle navigation failures. Never cache private pages, API data or receipts.
self.addEventListener("fetch", event => {
  const url = new URL(event.request.url);
  if (event.request.mode !== "navigate" || url.origin !== self.location.origin ||
      /^\/(api|ws|assets|\.well-known)(\/|$)/.test(url.pathname)) return;
  event.respondWith(fetch(event.request).catch(() => new Response(
    '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>EV Aggregator</title><body style="font:18px system-ui;background:#04140e;color:white;padding:10vw"><h1>EV Aggregator</h1><p>Reconnect to the internet to check your bookings and charging sessions.</p><a style="color:#6ee7b7" href="/">Try again</a></body></html>',
    {status: 503, headers: {"Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store"}}
  )));
});
