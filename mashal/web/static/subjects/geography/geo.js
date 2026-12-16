// Tap-to-learn maps. No network: the map is inline SVG, the names come from the lesson.
(function () {
  "use strict";
  var wrap = document.getElementById("geo-map");
  var data = document.getElementById("geo-hotspots");
  if (!wrap || !data) return;
  var svg = wrap.querySelector("svg");
  wrap.classList.add("geo-live");
  var hotspots = JSON.parse(data.textContent || "{}");
  var NS = "http://www.w3.org/2000/svg";
  var nameEl = document.getElementById("geo-fact-name");
  var textEl = document.getElementById("geo-fact-text");
  var labels = svg.ownerDocument.createElementNS(NS, "g");
  labels.setAttribute("class", "labels");
  svg.appendChild(labels);
  var picking = null; // index of the practice question waiting for a tap

  function feature(key) { return svg.querySelector('[data-key="' + key + '"]'); }

  Object.keys(hotspots).forEach(function (key) {
    var el = feature(key);
    if (!el) return;
    el.classList.add("active");
    el.setAttribute("tabindex", "0");
    el.setAttribute("role", "button");
    el.setAttribute("aria-label", hotspots[key].name);
    var t = document.createElementNS(NS, "text");
    t.setAttribute("x", el.getAttribute("data-x"));
    t.setAttribute("y", el.getAttribute("data-y"));
    t.setAttribute("text-anchor", "middle");
    t.setAttribute("class", "label" + (Object.keys(hotspots).length > 12 ? " small" : ""));
    t.textContent = hotspots[key].name;
    labels.appendChild(t);
  });

  function choose(key) {
    svg.querySelectorAll(".chosen").forEach(function (e) { e.classList.remove("chosen"); });
    var el = feature(key);
    if (el) el.classList.add("chosen");
    if (picking !== null) {
      var sel = document.getElementById("m" + picking);
      if (sel && !sel.disabled) sel.value = key;
      picking = null;
      wrap.classList.remove("picking");
    }
    nameEl.textContent = hotspots[key].name;
    textEl.textContent = hotspots[key].fact;
  }

  function keyOf(target) {
    var el = target.closest ? target.closest("[data-key]") : null;
    var key = el && el.getAttribute("data-key");
    return key && hotspots[key] ? key : null;
  }

  svg.addEventListener("click", function (ev) {
    var key = keyOf(ev.target);
    if (key) choose(key);
  });
  svg.addEventListener("keydown", function (ev) {
    if (ev.key !== "Enter" && ev.key !== " ") return;
    var key = keyOf(ev.target);
    if (key) { ev.preventDefault(); choose(key); }
  });

  var toggle = document.getElementById("geo-names");
  if (toggle) toggle.addEventListener("click", function () {
    labels.style.display = labels.style.display === "none" ? "" : "none";
  });

  document.querySelectorAll(".geo-pick").forEach(function (b) {
    b.addEventListener("click", function () {
      picking = Number(b.getAttribute("data-q"));
      labels.style.display = "none"; // practice is fairer without the names
      wrap.classList.add("picking");
      wrap.scrollIntoView({ behavior: "smooth", block: "center" });
    });
  });
})();
