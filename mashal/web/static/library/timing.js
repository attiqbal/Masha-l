// Teacher tool: tap along with a recording to record when each word starts. The recording
// never leaves this device; the page only reads it to play it.
"use strict";

document.addEventListener("DOMContentLoaded", () => {
  const root = document.querySelector("[data-timing]");
  if (!root) return;
  const total = Number(root.dataset.words);
  const words = Array.from(root.querySelectorAll(".w"));
  const audio = root.querySelector("[data-audio]");
  const file = root.querySelector("[data-file]");
  const start = root.querySelector("[data-start]");
  const tap = root.querySelector("[data-tap]");
  const undo = root.querySelector("[data-undo]");
  const out = root.querySelector("[data-out]");
  let name = "";
  let times = [];

  function render() {
    words.forEach((w, i) => {
      w.classList.toggle("done", i < times.length);
      w.classList.toggle("on", i === times.length - 1);
    });
    tap.disabled = times.length >= total || audio.paused;
    undo.disabled = !times.length;
    out.value = times.length === total
      ? JSON.stringify({ file: name, timings: times, recorded_by: "" }, null, 1)
      : `${times.length} of ${total} words`;
  }

  file.addEventListener("change", () => {
    const f = file.files[0];
    if (!f) return;
    name = f.name.replace(/[^A-Za-z0-9._-]/g, "-");
    audio.src = URL.createObjectURL(f);
    times = [];
    start.disabled = false;
    render();
  });
  start.addEventListener("click", () => { times = []; audio.currentTime = 0; audio.play(); });
  audio.addEventListener("play", render);
  audio.addEventListener("pause", render);
  function mark() {
    if (tap.disabled) return;
    times.push(Math.round(audio.currentTime * 100) / 100);
    render();
  }
  tap.addEventListener("click", mark);
  undo.addEventListener("click", () => { times.pop(); render(); });
  document.addEventListener("keydown", (e) => {
    if (e.code === "Space" && document.activeElement !== file) { e.preventDefault(); mark(); }
  });
  render();
});
