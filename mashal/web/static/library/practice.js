// Letter and word practice. The hub sends a deck of items due for this pupil; the deck is kept
// on the device, so practice carries on if the Wi-Fi drops. Answers are marked here at once
// (an exact match, the same fixed rule the hub uses) and queued in the outbox; the hub marks
// them again and moves each item through its review boxes.
"use strict";

document.addEventListener("DOMContentLoaded", () => {
  const root = document.querySelector("[data-practice]");
  if (!root) return;
  const M = window.Mashal;
  const stage = root.querySelector("[data-stage]");
  const status = root.querySelector("[data-status]");
  const T = root.dataset; // translated strings: T.tWellDone etc.
  const MAX_AGE_MS = 7 * 24 * 3600 * 1000;

  const p = M.pupil.get();
  if (!p) return;
  const DECK_KEY = "mashal.deck." + p.id;

  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }

  function answeredOffline() {
    return new Set(M.outbox.read().answers.filter((a) => a.pupil === p.id).map((a) => a.item));
  }

  function cachedDeck() {
    const d = M.readJson(DECK_KEY, null);
    if (!d || !Array.isArray(d.items)) return [];
    if (Date.now() - Date.parse(d.kept_at) > MAX_AGE_MS) return [];
    const done = answeredOffline();
    return d.items.filter((it) => !done.has(it.id));
  }

  async function loadDeck() {
    await M.flush(); // the hub should see earlier answers before it picks what is due
    try {
      const res = await fetch("/library/api/deck?pupil=" + encodeURIComponent(p.id));
      if (res.redirected || res.status === 401) { location.href = "/"; return []; } // signed out
      if (!res.ok) throw new Error(String(res.status));
      const d = await res.json();
      M.writeJson(DECK_KEY, { kept_at: new Date().toISOString(), items: d.items });
      status.textContent = "";
      return d.items;
    } catch (e) {
      status.textContent = "Offline: practising from the copy kept on this tablet.";
      return cachedDeck();
    }
  }

  let queue = [];
  const retried = new Set();

  async function next() {
    if (!queue.length) {
      stage.innerHTML = "<p class='muted'>…</p>";
      queue = await loadDeck();
      if (!queue.length) {
        stage.innerHTML = "";
        stage.append(el("p", "big-msg", T.tNothingDue));
        return;
      }
    }
    show(queue.shift());
  }

  function answered(item, answer, box) {
    const correct = answer === item.answer;
    M.outbox.addAnswer({ pupil: p.id, item: item.id, answer });
    M.flush();
    if (!correct && !retried.has(item.id)) {
      retried.add(item.id);
      queue.push(item); // one more go at the end of this round
    }
    const fb = el("div", "feedback " + (correct ? "good" : "bad"));
    if (correct) {
      fb.append(el("p", "big-msg", "✓ " + T.tWellDone));
      box.append(fb);
      if (T.vWellDone && M.talking()) {
        M.say(T.vWellDone);
        setTimeout(next, 1800); // let "well done" finish before the next question speaks
      } else {
        setTimeout(next, 900);
      }
    } else {
      fb.append(el("p", "", T.tAnswerWas + " "), el("p", "ps-answer", item.answer));
      const b = el("button", "", T.tNext);
      b.addEventListener("click", next);
      fb.append(b);
      box.append(fb);
      b.focus();
    }
  }

  function show(item) {
    stage.innerHTML = "";
    const box = el("div", "item item-" + item.kind);
    stage.append(box);

    // Question, and how the prompt is shown, for each kind of item.
    const KIND = {
      picture: [T.tWhichWord, "picture"],
      match: [T.tWhichPicture, "word-prompt"],
      first: [T.tFirstLetter, "word-prompt"],
      missing: [T.tMissingLetter, "word-prompt"],
      shape: [T.tWhichLetter, "word-prompt letter-prompt"],
      build: [T.tBuildWord, ""],
    };
    const [question, promptClass] = KIND[item.kind] || ["", "word-prompt"];
    const q = el("p", "q", question);
    box.append(q);
    // Talking buttons: read the question aloud, and let the child hear it again.
    const VOICE = {
      picture: T.vWhichWord, match: T.vWhichPicture, first: T.vFirstLetter,
      missing: T.vMissingLetter, shape: T.vWhichLetter, build: T.vBuildWord,
    };
    const qVoice = VOICE[item.kind];
    if (qVoice) {
      const sb = el("button", "say", "🔊");
      sb.type = "button";
      sb.dataset.say = qVoice;
      sb.setAttribute("aria-label", "Listen to the question");
      q.append(" ", sb);
      if (M.talking()) M.say(qVoice, sb);
    }
    if (item.prompt) box.append(el("div", promptClass, item.prompt));

    if (item.kind === "build") {
      const built = el("div", "built", " ");
      const tiles = el("div", "choices tiles");
      let text = "";
      const tileButtons = item.choices.map((c) => {
        const b = el("button", "choice tile", c);
        b.type = "button";
        b.addEventListener("click", () => {
          text += c;
          built.textContent = text;
          b.disabled = true;
          if (tileButtons.every((x) => x.disabled)) {
            tileButtons.forEach((x) => (x.disabled = true));
            clear.disabled = true;
            answered(item, text, box);
          }
        });
        return b;
      });
      tiles.append(...tileButtons);
      const clear = el("button", "secondary", T.tClear);
      clear.type = "button";
      clear.addEventListener("click", () => {
        text = "";
        built.textContent = " ";
        tileButtons.forEach((x) => (x.disabled = false));
      });
      box.append(built, tiles, clear);
      return;
    }

    const choices = el("div", item.kind === "match" ? "choices pictures" : "choices");
    const buttons = item.choices.map((c) => {
      const b = el("button", "choice", c);
      b.type = "button";
      b.addEventListener("click", () => {
        buttons.forEach((x) => (x.disabled = true));
        b.classList.add(c === item.answer ? "right" : "wrong");
        answered(item, c, box);
      });
      return b;
    });
    choices.append(...buttons);
    box.append(choices);
  }

  // Time on this page, for the class's device-time record (equal access for girls and boys).
  // Counted only while the page is visible; queued when the pupil leaves.
  let visibleSince = document.visibilityState === "visible" ? performance.now() : null;
  let seconds = 0;
  function pause() {
    if (visibleSince !== null) seconds += (performance.now() - visibleSince) / 1000;
    visibleSince = null;
  }
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") visibleSince = performance.now();
    else pause();
  });
  window.addEventListener("pagehide", () => {
    pause();
    if (seconds >= 5) M.outbox.addEvent({ pupil: p.id, story: null, kind: "practice", seconds: Math.round(seconds) });
    seconds = 0;
  });

  next();
});
