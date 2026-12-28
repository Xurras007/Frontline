// Rede primeiro; sem internet, mostra a última versão guardada.
const CACHE = "frontline-v1";
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("fetch", e => {
  if (e.request.method !== "GET" || new URL(e.request.url).origin !== location.origin) return;
  e.respondWith(fetch(e.request).then(r => {
    if (r.ok) { const copia = r.clone(); caches.open(CACHE).then(c => c.put(e.request, copia)); }
    return r;
  }).catch(() => caches.match(e.request).then(r => r || Response.error())));
});
