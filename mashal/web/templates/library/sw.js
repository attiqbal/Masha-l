// Masha'l library offline cache, version {{ v }}.
//
// Browsers run this only when the hub is opened over HTTPS (docs/operations/HTTPS.md).
//
// - Static files, the font and story recordings: cache first (they have versioned names).
// - Pupil pages (shelf, stories, practice, letters): network first, and the copy kept for when
//   the Wi-Fi drops. Pages belong to one pupil (the hub marks them with X-Mashal-Pupil), so
//   they are kept per pupil, and a different pupil signing in, or signing out, deletes the
//   previous pupil's pages from this tablet.
// - Never cached: practice decks and answers (the page keeps its own deck and outbox),
//   teacher pages, and elders' recordings, which belong to the village.
const VERSION = "{{ v }}";
const STATIC = "mashal-library-" + VERSION;
const PAGES = "mashal-pages-"; // + pupil id
const META = "mashal-meta";
const PRECACHE = [
  "/static/base.css", "/static/fonts/fonts.css",
  "/static/display.css", "/static/display.js",
  "/static/fonts/NotoNaskhArabic-Regular.subset.woff2",
  "/static/fonts/NotoNaskhArabic-Bold.subset.woff2",
  "/static/library/library.css?v={{ v }}", "/static/library/common.js?v={{ v }}",
  "/static/library/reader.js?v={{ v }}", "/static/library/practice.js?v={{ v }}",
  "/static/library/letters.js?v={{ v }}",
];
const PUPIL_PAGE = /^\/library\/(|practice|letters|money|read\/\d+)$/;

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(STATIC).then((c) => c.addAll(PRECACHE)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(
    keys.filter((k) => k.startsWith("mashal-library-") && k !== STATIC).map((k) => caches.delete(k))
  )).then(() => self.clients.claim()));
});

// ---- which pupil's pages are kept --------------------------------------------------------

async function currentPupil() {
  const hit = await (await caches.open(META)).match("/__pupil");
  return hit ? hit.text() : null;
}

async function setPupil(id) {
  const before = await currentPupil();
  if (before === id) return;
  // A different pupil on this tablet: forget the previous pupil's pages.
  const keys = await caches.keys();
  await Promise.all(keys.filter((k) => k.startsWith(PAGES) && k !== PAGES + id).map((k) => caches.delete(k)));
  const meta = await caches.open(META);
  if (id === null) await meta.delete("/__pupil");
  else await meta.put("/__pupil", new Response(id));
}

// Bumped on sign-out, so a page fetched before it (say, the shelf still warming the cache)
// is not kept afterwards.
let epoch = 0;

self.addEventListener("message", (e) => {
  const msg = e.data || {};
  if (msg.type === "signed-out") {
    epoch += 1;
    e.waitUntil(setPupil(null));
  }
  if (msg.type === "warm" && Array.isArray(msg.urls)) e.waitUntil(warm(msg.urls));
});

// ---- fetching ----------------------------------------------------------------------------

async function keepPage(req, res, started) {
  const pupil = res.headers.get("X-Mashal-Pupil");
  if ((res.ok && !pupil) || res.type === "opaqueredirect") {
    // The hub answered a pupil page without a pupil, or sent the tablet to sign-in: nobody is
    // signed in on this tablet any more, even if they signed out somewhere we didn't see.
    epoch += 1;
    await setPupil(null);
    return;
  }
  if (!res.ok || !pupil || started !== epoch) return;
  await setPupil(pupil);
  await (await caches.open(PAGES + pupil)).put(req.url, res);
}

async function page(req) {
  try {
    const started = epoch;
    const res = await fetch(req);
    keepPage(req, res.clone(), started);
    return res;
  } catch (err) {
    const pupil = await currentPupil();
    if (pupil) {
      const cache = await caches.open(PAGES + pupil);
      const hit = (await cache.match(req.url)) || (await cache.match(new URL("/library/", req.url).href));
      if (hit) return hit;
    }
    throw err;
  }
}

// Recordings are played with Range requests; answer them from the cached whole file.
async function ranged(req, full) {
  const range = req.headers.get("range");
  if (!range) return full;
  const m = /bytes=(\d*)-(\d*)/.exec(range);
  const buf = await full.arrayBuffer();
  const start = m && m[1] ? Number(m[1]) : 0;
  const end = m && m[2] ? Math.min(Number(m[2]), buf.byteLength - 1) : buf.byteLength - 1;
  return new Response(buf.slice(start, end + 1), {
    status: 206,
    headers: {
      "Content-Type": full.headers.get("Content-Type") || "application/octet-stream",
      "Content-Range": `bytes ${start}-${end}/${buf.byteLength}`,
      "Content-Length": String(end - start + 1),
      "Accept-Ranges": "bytes",
    },
  });
}

async function cacheFirst(req) {
  const cache = await caches.open(STATIC);
  const hit = await cache.match(req.url);
  if (hit) return ranged(req, hit);
  if (req.headers.get("range")) {
    // Fetch the whole file once so later plays work offline; serve this play from it.
    const whole = await fetch(req.url, { credentials: "same-origin" });
    if (whole.ok && whole.status === 200) {
      await cache.put(req.url, whole.clone());
      return ranged(req, whole);
    }
    return fetch(req);
  }
  const res = await fetch(req);
  if (res.ok && res.status === 200) cache.put(req.url, res.clone());
  return res;
}

async function warm(urls) {
  const started = epoch;
  for (const u of urls) {
    if (started !== epoch) return; // signed out meanwhile
    const url = new URL(u, self.location.origin);
    if (url.origin !== self.location.origin) continue;
    try {
      if (url.pathname.startsWith("/library/audio/")) {
        const cache = await caches.open(STATIC);
        if (!(await cache.match(url.href))) {
          const res = await fetch(url.href, { credentials: "same-origin" });
          if (res.ok && res.status === 200) await cache.put(url.href, res);
        }
      } else if (PUPIL_PAGE.test(url.pathname)) {
        const res = await fetch(url.href, { credentials: "same-origin" });
        await keepPage(new Request(url.href), res, started);
      }
    } catch (e) {
      return; // offline again: stop, try next time
    }
  }
}

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;
  if (url.pathname.startsWith("/static/") || url.pathname.startsWith("/library/audio/") ||
      url.pathname.startsWith("/library/voice/")) {
    e.respondWith(cacheFirst(req));
  } else if (req.mode === "navigate" && PUPIL_PAGE.test(url.pathname)) {
    e.respondWith(page(req));
  }
});
