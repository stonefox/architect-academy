/* Offline cache for the app shell + content. VERSION is bumped by tools/build.py. */
const VERSION = '20261210051033';
const CACHE = 'caa-' + VERSION;
const FILES = ['./', 'index.html', 'styles.css', 'data/bank.js', 'js/store.js', 'js/engine.js', 'js/md.js', 'js/ui.js', 'reading/pro-weak-spots.html',
  'manifest.webmanifest', 'icons/icon-180.png', 'icons/icon-192.png', 'icons/icon-512.png'];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(FILES)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
// Network-first for same-origin files (so new content shows up when online), cache fallback offline.
// cache: 'no-cache' revalidates with the server instead of reusing the browser's HTTP cache (GitHub Pages sets max-age=600).
self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin) return;
  e.respondWith(
    fetch(e.request, { cache: 'no-cache' }).then((r) => {
      const copy = r.clone();
      caches.open(CACHE).then((c) => c.put(e.request, copy));
      return r;
    }).catch(() => caches.match(e.request, { ignoreSearch: true }).then((m) => m || caches.match('index.html')))
  );
});
