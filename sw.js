/* Keeps the app usable offline. tools/build.py fills in the version and file list. */
const CACHE = 'placemap-@@VERSION@@';
const FILES = /*@@FILES@@*/['./'];
self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(FILES.map(f => new Request(f, {cache: 'reload'})))).then(() => self.skipWaiting()));
});
/* Other projects on the same github.io address share this storage, so only touch our own caches. */
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k.startsWith('placemap-') && k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
/* Newest version when online, saved copy when not. */
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET' || !e.request.url.startsWith(self.registration.scope)) return;
  e.respondWith(fetch(e.request).catch(async () =>
    (await (await caches.open(CACHE)).match(e.request, {ignoreSearch: true})) || Response.error()));
});
