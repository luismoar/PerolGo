// Minimal service worker so PerolGo qualifies as an installable PWA
// without serving stale API data.
self.addEventListener('install', () => {
  self.skipWaiting()
})

self.addEventListener('activate', (event) => {
  event.waitUntil(self.clients.claim())
})

self.addEventListener('fetch', (event) => {
  if (event.request.url.includes('/api/') || event.request.url.includes('/version.json')) {
    return
  }
  event.respondWith(fetch(event.request))
})
