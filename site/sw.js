/* Tender Bondhu service worker: app shell stale-while-revalidate, data and pages network-first with cached fallback. */
const V = 'tb-v1';
const SHELL = ['./', 'index.html', 'style.css', 'app.js', 'icon.svg', 'manifest.webmanifest', 'data/tenders.json'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(V).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== V).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const r = e.request;
  if (r.method !== 'GET') return;
  const u = new URL(r.url);
  if (u.origin !== location.origin) return;
  const put = res => { if (res && res.ok) { const c = res.clone(); caches.open(V).then(ca => ca.put(r.mode === 'navigate' ? 'index.html' : u.pathname.endsWith('tenders.json') ? 'data/tenders.json' : r, c)); } return res; };
  if (r.mode === 'navigate' || u.pathname.endsWith('/data/tenders.json')) {
    e.respondWith(fetch(r).then(put).catch(() => caches.match(r.mode === 'navigate' ? 'index.html' : 'data/tenders.json')));
    return;
  }
  e.respondWith(caches.match(r, { ignoreSearch: true }).then(hit => {
    const net = fetch(r).then(put).catch(() => hit);
    return hit || net;
  }));
});
