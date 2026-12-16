// Shared by every library page: the chosen pupil, the outbox and text size.
//
// The outbox keeps practice answers and reading events on this device until the hub has them.
// Each entry carries its own key, so sending it twice (a dropped reply, two tabs) stores it
// once. Entries leave the outbox only when the hub answers for them; with no Wi-Fi they wait.
// Plain localStorage, no service worker needed: hubs often serve plain HTTP on the school
// network, where browsers allow no service worker.
"use strict";

(function () {
  const OUTBOX_KEY = "mashal.outbox.v1";
  const SIZE_KEY = "mashal.textsize";
  const BATCH = 100;

  function readJson(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch (e) {
      return fallback;
    }
  }

  function writeJson(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
      return true;
    } catch (e) {
      return false; // storage full or blocked
    }
  }

  // crypto.randomUUID needs a secure origin; getRandomValues works over plain HTTP too.
  function newKey() {
    const b = new Uint8Array(16);
    crypto.getRandomValues(b);
    return Array.from(b, (x) => x.toString(16).padStart(2, "0")).join("");
  }

  // The signed-in pupil, as the hub rendered this page. Pupils sign in on the hub by picking
  // their name; the page only needs their id to label outbox entries.
  const pupil = {
    get() {
      const m = document.querySelector('meta[name="mashal-pupil"]');
      return m ? { id: Number(m.content) } : null;
    },
  };

  function readOutbox() {
    const box = readJson(OUTBOX_KEY, null);
    return box && Array.isArray(box.answers) && Array.isArray(box.events) ? box : { answers: [], events: [] };
  }

  const outbox = {
    read: readOutbox,
    addAnswer(a) {
      const box = readOutbox();
      box.answers.push(Object.assign({ key: newKey(), at: new Date().toISOString() }, a));
      writeJson(OUTBOX_KEY, box);
    },
    addEvent(e) {
      const box = readOutbox();
      box.events.push(Object.assign({ key: newKey() }, e));
      writeJson(OUTBOX_KEY, box);
    },
    size() {
      const box = readOutbox();
      return box.answers.length + box.events.length;
    },
  };

  let flushing = null;

  // Send what is waiting. Resolves to the hub's per-entry results, or null if it could not
  // reach the hub (everything stays for next time).
  function flush() {
    if (flushing) return flushing;
    const box = readOutbox();
    if (!box.answers.length && !box.events.length) return Promise.resolve({});
    const batch = { answers: box.answers.slice(0, BATCH), events: box.events.slice(0, BATCH) };
    flushing = fetch("/library/api/sync", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(batch),
    }).then((res) => {
      // Hub unwell, or this device was closed: keep everything until it can be sent.
      if (res.status >= 500 || res.status === 401 || res.status === 403) return null;
      if (!res.ok) {
        // The hub will never take this batch as it is (malformed). Drop it so it does not
        // block everything behind it.
        return { dropped: true, results: Object.fromEntries(
          [...batch.answers, ...batch.events].map((x) => [x.key, { status: "rejected" }])) };
      }
      return res.json();
    }).then((body) => {
      if (!body) return null;
      const done = new Set(Object.keys(body.results || {}));
      // Re-read: entries may have been added while the request was out.
      const now = readOutbox();
      now.answers = now.answers.filter((x) => !done.has(x.key));
      now.events = now.events.filter((x) => !done.has(x.key));
      writeJson(OUTBOX_KEY, now);
      if (outbox.size()) setTimeout(flush, 0);
      return body.results || {};
    }).catch(() => null).finally(() => { flushing = null; });
    return flushing;
  }

  // Keep this pupil's practice deck on the tablet while the Wi-Fi is up, so practice works
  // when it drops even if the pupil has not opened the practice page yet today.
  const DECK_FRESH_MS = 30 * 60 * 1000;
  function keepDeck() {
    const p = pupil.get();
    if (!p || !navigator.onLine || document.querySelector("[data-practice]")) return;
    const key = "mashal.deck." + p.id;
    const d = readJson(key, null);
    if (d && Date.now() - Date.parse(d.kept_at) < DECK_FRESH_MS) return;
    fetch("/library/api/deck")
      .then((res) => (res.ok && !res.redirected ? res.json() : null))
      .then((body) => {
        if (body && body.pupil === p.id) writeJson(key, { kept_at: new Date().toISOString(), items: body.items });
      })
      .catch(() => {});
  }

  function applySize(step) {
    let size = readJson(SIZE_KEY, 0) + step;
    size = Math.max(-2, Math.min(4, size));
    writeJson(SIZE_KEY, size);
    document.documentElement.style.setProperty("--read-scale", String(1 + size * 0.15));
  }

  // ---- reading comfort: text size, high contrast, talking buttons ----------------------------
  // The hub renders the pupil's choices on <html>. A change applies at once and is sent to
  // the hub; with no Wi-Fi it waits on this tablet and is sent with the next page.
  const html = document.documentElement;

  function pendingKey() {
    const p = pupil.get();
    return p ? "mashal.prefs.pending." + p.id : null;
  }

  function showPrefs(prefs) {
    if ("text_size" in prefs) html.dataset.size = String(prefs.text_size);
    if ("high_contrast" in prefs) {
      if (prefs.high_contrast) html.dataset.contrast = "high";
      else delete html.dataset.contrast;
    }
    document.querySelectorAll("[data-pref-size]").forEach((b) =>
      b.setAttribute("aria-pressed", String(b.dataset.prefSize === html.dataset.size)));
    document.querySelectorAll("[data-pref-toggle]").forEach((b) => {
      const on = b.dataset.prefToggle === "high_contrast" ? html.dataset.contrast === "high" : "talking" in html.dataset;
      b.setAttribute("aria-pressed", String(on));
    });
  }

  async function sendPrefs(change) {
    const key = pendingKey();
    if (!key) return false;
    const all = Object.assign(readJson(key, {}), change);
    writeJson(key, all);
    try {
      const res = await fetch("/library/api/prefs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(all),
      });
      if (!res.ok) return false;
      localStorage.removeItem(key);
      return true;
    } catch (e) {
      return false;
    }
  }

  function setupComfort() {
    const key = pendingKey();
    const waiting = key ? readJson(key, null) : null;
    if (waiting) {
      // A change made offline: show it now and send it again.
      showPrefs(waiting);
      sendPrefs({});
    }
    document.querySelectorAll("[data-pref-size]").forEach((b) => b.addEventListener("click", () => {
      const change = { text_size: Number(b.dataset.prefSize) };
      showPrefs(change);
      sendPrefs(change);
    }));
    document.querySelectorAll("[data-pref-toggle]").forEach((b) => b.addEventListener("click", async () => {
      const name = b.dataset.prefToggle;
      if (name === "high_contrast") {
        const change = { high_contrast: html.dataset.contrast !== "high" };
        showPrefs(change);
        sendPrefs(change);
      } else {
        // Talking buttons are drawn by the hub, so the page reloads to show or hide them.
        const change = { talking: !("talking" in html.dataset) };
        if (change.talking) html.dataset.talking = "";
        else delete html.dataset.talking;
        showPrefs({});
        if (await sendPrefs(change)) location.reload();
      }
    }));
  }

  // One player for every talking button, so two labels never talk at once.
  const voice = new Audio();
  let playingButton = null;

  function say(url, button) {
    if (!url) return;
    if (playingButton) playingButton.classList.remove("playing");
    voice.pause();
    voice.src = url;
    playingButton = button || null;
    if (playingButton) playingButton.classList.add("playing");
    voice.play().catch(() => {}); // autoplay may be blocked until the child taps once
  }
  voice.addEventListener("ended", () => {
    if (playingButton) playingButton.classList.remove("playing");
    playingButton = null;
  });

  function talking() {
    return "talking" in html.dataset;
  }

  document.addEventListener("click", (e) => {
    const b = e.target.closest && e.target.closest("button.say");
    if (b) {
      e.preventDefault();
      say(b.dataset.say, b);
    }
  });

  document.addEventListener("DOMContentLoaded", () => {
    applySize(0);
    setupComfort();
    document.querySelectorAll("[data-size]").forEach((b) => {
      b.addEventListener("click", () => applySize(Number(b.dataset.size)));
    });

    flush();
    setInterval(flush, 30000);
    keepDeck();
    window.addEventListener("online", flush);

    if ("serviceWorker" in navigator && window.isSecureContext) {
      navigator.serviceWorker.register("/library/sw.js", { scope: "/library/" }).catch(() => {});
      // Signing out: forget this pupil's pages on the tablet.
      document.querySelectorAll('form[action="/signout"]').forEach((f) => {
        f.addEventListener("submit", (ev) => {
          if (f.dataset.cleared) return;
          // Tell the service worker (so it stops keeping pages), clear the caches from the
          // page itself, and only then send the form: a message alone can be lost while
          // the page unloads.
          ev.preventDefault();
          const sw = navigator.serviceWorker.controller;
          if (sw) sw.postMessage({ type: "signed-out" });
          const done = () => { if (f.dataset.cleared) return; f.dataset.cleared = "1"; f.submit(); };
          caches.keys()
            .then((keys) => Promise.all(keys
              .filter((k) => k.startsWith("mashal-pages-") || k === "mashal-meta")
              .map((k) => caches.delete(k))))
            .then(done, done);
          setTimeout(done, 1500);
        });
      });
      // On the shelf, keep every story (and its recording) for when the Wi-Fi drops.
      const keep = Array.from(document.querySelectorAll("[data-keep]"));
      if (keep.length && navigator.onLine) {
        navigator.serviceWorker.ready.then((reg) => {
          const urls = ["/library/practice", "/library/letters", "/library/money"];
          keep.forEach((a) => {
            urls.push(a.getAttribute("href"));
            if (a.dataset.audio) urls.push(a.dataset.audio);
          });
          if (reg.active) reg.active.postMessage({ type: "warm", urls });
        });
      }
    }
  });

  window.Mashal = { pupil, outbox, flush, newKey, readJson, writeJson, say, talking };
})();
