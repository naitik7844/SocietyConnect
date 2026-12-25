/* SocietyConnect service worker: installable PWA + offline fallback shell. */
const CACHE_NAME = 'societyconnect-shell-v1';
const SHELL_ASSETS = [
  '/static/offline.html',
  '/static/favicon.svg',
  '/static/manifest.webmanifest',
  '/static/icons/icon-192.png',
  '/static/css/variables.css',
  '/static/css/enhancements.css',
  '/static/js/enhancements.js'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(SHELL_ASSETS).catch(() => undefined))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;

  let url;
  try {
    url = new URL(request.url);
  } catch (err) {
    return;
  }
  if (url.origin !== self.location.origin) return;

  // Never cache authenticated or transactional endpoints.
  if (
    url.pathname.startsWith('/auth/') ||
    url.pathname.startsWith('/billing/checkout') ||
    url.pathname.startsWith('/billing/pay-all') ||
    url.pathname.startsWith('/uploads/') ||
    url.pathname.startsWith('/notifications/') ||
    url.pathname.startsWith('/healthz') ||
    url.pathname.startsWith('/sw.js')
  ) {
    return;
  }

  if (request.mode === 'navigate') {
    // Network-first for pages so data is always fresh; fall back to offline shell.
    event.respondWith(
      fetch(request).catch(() =>
        caches.match('/static/offline.html').then((cached) =>
          cached || new Response('<h1>You are offline</h1>', {
            status: 503,
            headers: { 'Content-Type': 'text/html; charset=utf-8' }
          })
        )
      )
    );
    return;
  }

  if (url.pathname.startsWith('/static/')) {
    // Stale-while-revalidate for static assets (CSS, JS, icons).
    event.respondWith(
      caches.match(request).then((cached) => {
        const network = fetch(request)
          .then((response) => {
            if (response && response.ok) {
              const copy = response.clone();
              caches.open(CACHE_NAME).then((cache) => cache.put(request, copy)).catch(() => undefined);
            }
            return response;
          })
          .catch(() => cached);
        return cached || network;
      })
    );
  }
});
