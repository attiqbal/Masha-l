// Masha'l library offline cache, version {{ v }}.
// Static files, fonts and story recordings: cache first. Pages are never cached, because they
// belong to whichever pupil is signed in; the practice page keeps its own deck and outbox.
const CACHE = "mashal-library-{{ v }}";
const PRECACHE = [
  "/static/base.css", "/static/fonts/fonts.css",
  "/static/fonts/NotoNaskhArabic-Regular.subset.woff2",
  "/static/fonts/NotoNaskhArabic-Bold.subset.woff2",
  "/static/library/library.css?v={{ v }}", "/static/library/common.js?v={{ v }}",
  "/static/library/reader.js?v={{ v }}", "/static/library/practice.js?v={{ v }}",
  "/static/library/letters.js?v={{ v }}",
];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(PRECACHE)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(
    keys.filter((k) => k.startsWith("mashal-library-") && k !== CACHE).map((k) => caches.delete(k))
  )).then(() => self.clients.claim()));
});

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;
  const cacheFirst = url.pathname.startsWith("/static/") || url.pathname.startsWith("/library/audio/");
  if (cacheFirst) {
    e.respondWith(caches.match(req).then((hit) => hit || fetch(req).then((res) => {
      if (res.ok && req.headers.get("range") === null) {
        const copy = res.clone();
        caches.open(CACHE).then((c) => c.put(req, copy));
      }
      return res;
    })));
  }
});
