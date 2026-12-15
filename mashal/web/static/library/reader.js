// Story reader: read-along highlighting with the teacher's recording, tap a word to hear it
// from there, and a note of reading time for the class's device-time record.
"use strict";

document.addEventListener("DOMContentLoaded", () => {
  const article = document.querySelector(".reader");
  if (!article) return;
  const storyId = Number(article.dataset.story);
  const words = Array.from(article.querySelectorAll(".w"));
  const audio = article.querySelector("audio");
  const button = article.querySelector("[data-listen]");
  const timings = article.dataset.timings ? JSON.parse(article.dataset.timings) : null;
  const M = window.Mashal;

  let current = -1;
  function highlight(i) {
    if (i === current) return;
    if (current >= 0 && words[current]) words[current].classList.remove("on");
    current = i;
    if (i >= 0 && words[i]) {
      words[i].classList.add("on");
      const r = words[i].getBoundingClientRect();
      if (r.top < 0 || r.bottom > window.innerHeight) words[i].scrollIntoView({ block: "center", behavior: "smooth" });
    }
  }

  // Last word whose start time has passed (binary search: stories can run to hundreds of words).
  function wordAt(t) {
    let lo = 0, hi = timings.length - 1, ans = -1;
    while (lo <= hi) {
      const mid = (lo + hi) >> 1;
      if (timings[mid] <= t) { ans = mid; lo = mid + 1; } else { hi = mid - 1; }
    }
    return ans;
  }

  let listened = 0, lastTick = null, raf = null;
  function tick() {
    highlight(wordAt(audio.currentTime));
    const now = performance.now();
    if (lastTick !== null) listened += (now - lastTick) / 1000;
    lastTick = now;
    raf = requestAnimationFrame(tick);
  }

  if (audio && timings) {
    audio.addEventListener("play", () => {
      button.textContent = "⏸ " + button.dataset.pause;
      lastTick = null;
      raf = requestAnimationFrame(tick);
    });
    audio.addEventListener("pause", () => {
      button.textContent = "🔊 " + button.dataset.play;
      cancelAnimationFrame(raf);
      lastTick = null;
    });
    audio.addEventListener("ended", () => highlight(-1));
    button.addEventListener("click", () => (audio.paused ? audio.play() : audio.pause()));
  }

  words.forEach((w, i) => {
    w.addEventListener("click", () => {
      if (audio && timings) {
        audio.currentTime = timings[i];
        audio.play();
      } else {
        highlight(i === current ? -1 : i); // no recording: a finger to follow the line
      }
    });
  });

  // Reading time, recorded once when the page is left. Only for a chosen pupil.
  const opened = performance.now();
  let sent = false;
  function record(finished) {
    const p = M.pupil.get();
    if (!p || sent) return;
    sent = true;
    const seconds = Math.round((performance.now() - opened) / 1000);
    M.outbox.addEvent({ pupil: p.id, story: storyId, kind: "open", seconds });
    if (listened >= 1) M.outbox.addEvent({ pupil: p.id, story: storyId, kind: "listen", seconds: Math.round(listened) });
    if (finished) M.outbox.addEvent({ pupil: p.id, story: storyId, kind: "finish", seconds });
  }
  const finish = article.querySelector("[data-finish]");
  if (finish) finish.addEventListener("click", () => record(true));
  window.addEventListener("pagehide", () => record(false));
});
