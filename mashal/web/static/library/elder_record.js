// Record an elder's story in the browser, where the browser allows it (HTTPS or localhost),
// and put the recording into the form's file field. Nothing is sent until the form is saved.
"use strict";

document.addEventListener("DOMContentLoaded", () => {
  const form = document.querySelector("[data-elder-form]");
  if (!form) return;
  const box = form.querySelector("[data-recorder]");
  const off = form.querySelector("[data-recorder-off]");
  const can = window.isSecureContext && navigator.mediaDevices && window.MediaRecorder;
  if (!can) return;
  box.hidden = false;
  off.hidden = true;
  const start = form.querySelector("[data-rec-start]");
  const stop = form.querySelector("[data-rec-stop]");
  const status = form.querySelector("[data-rec-status]");
  const preview = form.querySelector("[data-rec-preview]");
  const file = form.querySelector("[data-file]");
  let rec = null, chunks = [], began = 0, timer = null;

  start.addEventListener("click", async () => {
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (e) {
      status.textContent = "The microphone is not available.";
      return;
    }
    const type = MediaRecorder.isTypeSupported("audio/webm") ? "audio/webm" : "audio/ogg";
    rec = new MediaRecorder(stream, { mimeType: type });
    chunks = [];
    rec.ondataavailable = (e) => chunks.push(e.data);
    rec.onstop = () => {
      stream.getTracks().forEach((t) => t.stop());
      clearInterval(timer);
      const blob = new Blob(chunks, { type });
      const ext = type === "audio/webm" ? "webm" : "ogg";
      const dt = new DataTransfer();
      dt.items.add(new File([blob], `elder-story.${ext}`, { type }));
      file.files = dt.files;
      preview.src = URL.createObjectURL(blob);
      preview.hidden = false;
      status.textContent = "Recorded. Listen, then save the form below.";
      start.disabled = false;
      stop.disabled = true;
    };
    rec.start(1000);
    began = Date.now();
    timer = setInterval(() => {
      const s = Math.round((Date.now() - began) / 1000);
      status.textContent = `Recording… ${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
    }, 500);
    start.disabled = true;
    stop.disabled = false;
  });
  stop.addEventListener("click", () => rec && rec.state !== "inactive" && rec.stop());
});
