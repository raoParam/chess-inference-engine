const ASSET_CACHE = "chesslysis-assets-v3";

self.addEventListener("install", () => {
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== ASSET_CACHE).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET") return;
  const url = new URL(event.request.url);

  const isSameOriginAsset =
    url.origin === self.location.origin &&
    (url.pathname.startsWith("/pieces/") || url.pathname.startsWith("/bots/") || url.pathname.startsWith("/avatars/") || url.pathname === "/coach.webp" || url.pathname.startsWith("/icon"));

  // Cache-first for bundled piece SVGs, app icons, and avatars.
  if (isSameOriginAsset) {
    event.respondWith(
      caches.open(ASSET_CACHE).then((cache) =>
        cache.match(event.request).then((cached) => {
          if (cached) return cached;
          return fetch(event.request).then((response) => {
            if (response.ok || response.type === "opaque") {
              cache.put(event.request, response.clone());
            }
            return response;
          });
        })
      )
    );
    return;
  }

  if (url.origin !== self.location.origin) return;
  event.respondWith(fetch(event.request));
});
