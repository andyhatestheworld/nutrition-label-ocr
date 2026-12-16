// GitHub Pages cannot send the two headers a page needs before it may use more than one
// processor core, so this service worker adds them. Without it everything still works,
// only about half as fast. It stores nothing.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", e => {
  if (e.request.method !== "GET" || (e.request.cache === "only-if-cached" && e.request.mode !== "same-origin")) return;
  e.respondWith(fetch(e.request).then(res => {
    if (res.status === 0) return res;             // opaque: nothing can be added
    const headers = new Headers(res.headers);
    headers.set("Cross-Origin-Opener-Policy", "same-origin");
    headers.set("Cross-Origin-Embedder-Policy", "require-corp");
    headers.set("Cross-Origin-Resource-Policy", "cross-origin");
    return new Response([204, 205, 304].includes(res.status) ? null : res.body, { status: res.status, statusText: res.statusText, headers });
  }));
});
