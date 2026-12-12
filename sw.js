// Meteo Abrucena: funciona sin conexión con la última versión guardada.
const CACHE = 'meteo-abrucena-v11';
const SHELL = ['./', './index.html', './manifest.webmanifest', './icons/icon-192.png', './icons/icon-512.png', './icons/apple-touch-icon.png', './icons/favicon-64.png', './assets/logo-ametse.jpg'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)));
  self.skipWaiting();
});

self.addEventListener('activate', e => {
  e.waitUntil(caches.keys()
    .then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET') return;
  const u = new URL(e.request.url);
  // Los datos meteorológicos siempre se piden a la red
  if (u.hostname === 'api.weather.com' || u.hostname === 'raw.githubusercontent.com') return;
  const guardar = res => { const copia = res.clone(); caches.open(CACHE).then(c => c.put(e.request, copia)); return res; };
  if (u.origin === location.origin) {
    // La app: red primero, para recibir las mejoras; si no hay conexión, la copia guardada
    e.respondWith(fetch(e.request).then(guardar)
      .catch(() => caches.match(e.request).then(r => r || caches.match('./index.html'))));
    return;
  }
  // Tipos de letra y logos oficiales: copia guardada primero
  e.respondWith(caches.match(e.request).then(r => r || fetch(e.request).then(guardar)));
});
