const CACHE_NAME = "saploguard-shell-v3";
const SHELL_FILES = [
  "./",
  "./index.html",
  "./monitoring.html",
  "./watering.html",
  "./plant-profiles.html",
  "./settings.html",
  "./css/style.css",
  "./css/saploguard-refresh.css",
  "./js/app.js",
  "./js/api.js",
  "./js/config.js",
];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_FILES)));
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(
      keys.filter((key) => key.startsWith("saploguard-shell-") && key !== CACHE_NAME)
        .map((key) => caches.delete(key)),
    )),
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin || url.pathname.startsWith("/api/")) return;

  event.respondWith((async () => {
    try {
      const response = await fetch(request);
      if (response.ok) {
        const cache = await caches.open(CACHE_NAME);
        await cache.put(request, response.clone());
      }
      return response;
    } catch (_) {
      return (await caches.match(request)) || (request.mode === "navigate" ? caches.match("./index.html") : Response.error());
    }
  })());
});
