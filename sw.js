// Dog Dash offline support.
// Network first, so a new version of the game shows up as soon as it's published;
// the cached copy is only used when there's no connection.
// Songs (music/*.mp3) are the exception: they're big and never change under the same name
// (the game asks for them with a ?v= tag that changes if a song is replaced), so once a song
// has been downloaded it's played from the cache.
const CACHE = 'dogdash-v2';
const CORE = ['./', './index.html', './apple-touch-icon.png'];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(CORE)).catch(() => {}));
  self.skipWaiting();
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

function fetchAndStore(req) {
  return fetch(req).then((res) => {
    if (res.status === 200) {   // not partial (206) responses, which can't be cached
      const copy = res.clone();
      caches.open(CACHE).then((c) => c.put(req, copy));
    }
    return res;
  });
}

self.addEventListener('fetch', (e) => {
  const req = e.request;
  const url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== self.location.origin) return;
  if (url.pathname.includes('/music/')) {
    e.respondWith(caches.match(req).then((hit) => hit || fetchAndStore(req)));
    return;
  }
  e.respondWith(
    fetchAndStore(req).catch(() =>
      caches.match(req, { ignoreSearch: true }).then((hit) => hit || (req.mode === 'navigate' ? caches.match('./index.html') : undefined))
    )
  );
});
