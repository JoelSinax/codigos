// Service worker: guarda la app y el catálogo en el teléfono para usarla sin internet.
const V = 'sb-codigos-202612221221';
const FOTOS = 'sb-fotos';
const SHELL = ['./', './index.html', './catalogo.json', './fichas.json', './manifest.json', './icon-192.png', './icon-512.png', './apple-touch-icon.png', './zxing.min.js', './logo-sinax.png', './logo-bekax.png'];
self.addEventListener('install', e => {
  e.waitUntil(caches.open(V).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== V && k !== FOTOS).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
// Catálogo, fichas e index: primero internet (para traer la versión nueva), si no hay señal usa la copia guardada.
// Íconos y manifest: primero la copia guardada.
self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;
  if (url.pathname.includes('/fotos/') || url.pathname.includes('/fichas/')) {
    // Fotos y PDF de fichas: se guardan la primera vez que se ven y después funcionan sin internet
    e.respondWith(caches.open(FOTOS).then(async c => {
      const hit = await c.match(req);
      if (hit) return hit;
      const r = await fetch(req);
      if (r.ok) c.put(req, r.clone());
      return r;
    }));
    return;
  }
  const fresh = req.mode === 'navigate' || url.pathname.endsWith('catalogo.json') || url.pathname.endsWith('fichas.json') || url.pathname.endsWith('index.html');
  if (fresh) {
    e.respondWith((async () => {
      const c = await caches.open(V);
      try {
        const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), 5000);
        const r = await fetch(req, { signal: ctl.signal, cache: 'no-cache' }); clearTimeout(t);
        if (r.ok) c.put(req.mode === 'navigate' ? './index.html' : req, r.clone());
        return r;
      } catch (err) {
        return (await c.match(req, { ignoreSearch: true })) || (await c.match('./index.html')) || Response.error();
      }
    })());
  } else {
    e.respondWith(caches.match(req, { ignoreSearch: true }).then(r => r || fetch(req)));
  }
});
