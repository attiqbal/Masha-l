// Letter chart: tap a letter to see its four shapes. The shapes come from the font itself,
// using the zero-width joiner, so they always match the letters in the stories.
"use strict";

document.addEventListener("DOMContentLoaded", () => {
  const panel = document.querySelector("[data-letter-panel]");
  if (!panel) return;
  const ZWJ = "‍";
  const form = (name) => panel.querySelector(`[data-form="${name}"]`);
  let active = null;

  document.querySelectorAll("[data-letter]").forEach((b) => {
    b.addEventListener("click", () => {
      const l = b.dataset.letter;
      const joins = b.dataset.joins === "1"; // joins to the next letter (on its left)
      form("isolated").textContent = l;
      form("initial").textContent = joins ? l + ZWJ : l;
      form("medial").textContent = joins ? ZWJ + l + ZWJ : ZWJ + l;
      form("final").textContent = ZWJ + l;
      panel.querySelector("[data-example]").textContent = b.dataset.example;
      panel.querySelector("[data-example-en]").textContent = b.dataset.exampleEn;
      panel.hidden = false;
      if (active) active.classList.remove("on");
      active = b;
      b.classList.add("on");
      panel.scrollIntoView({ block: "nearest", behavior: "smooth" });
    });
  });
});
