// Screen mode for slow or grey screens (e-paper). Runs in <head>, before the page draws, so an
// e-paper tablet never has to redraw the page twice.
// "epaper" is on when the screen says it is slow or grey, or when it was switched on for this
// tablet on /tablet/display-test (kept in localStorage, nothing is sent to the hub).
(function () {
  var mode = null;
  try { mode = localStorage.getItem("mashal.display"); } catch (e) { /* storage blocked */ }
  var slow = window.matchMedia && window.matchMedia("(update: slow), (monochrome)").matches;
  if (mode === "epaper" || (mode !== "lcd" && slow)) {
    document.documentElement.classList.add("epaper");
  }
})();
