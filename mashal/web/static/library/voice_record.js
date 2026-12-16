// Record a screen label in the browser (HTTPS or localhost only) and upload it at once.
// Tap "Record", say the label, tap "Stop". Over plain HTTP the file field is used instead.
"use strict";

document.addEventListener("DOMContentLoaded", () => {
  const can = window.isSecureContext && navigator.mediaDevices && window.MediaRecorder;
  if (!can) return;
  document.querySelectorAll("[data-recorder-off]").forEach((x) => (x.hidden = true));
  document.querySelectorAll("[data-voice-form]").forEach((form) => {
    const rec = form.querySelector("[data-rec]");
    form.querySelector("[data-file]").hidden = true;
    form.querySelector("[data-upload]").hidden = true;
    rec.hidden = false;
    let recorder = null;
    let chunks = [];
    rec.addEventListener("click", async () => {
      if (recorder) {
        recorder.stop();
        return;
      }
      let stream;
      try {
        stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      } catch (e) {
        rec.textContent = "No microphone";
        return;
      }
      const type = MediaRecorder.isTypeSupported("audio/webm") ? "audio/webm" : "audio/ogg";
      recorder = new MediaRecorder(stream, { mimeType: type });
      chunks = [];
      recorder.ondataavailable = (e) => chunks.push(e.data);
      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        recorder = null;
        rec.textContent = "Saving…";
        rec.disabled = true;
        const body = new FormData();
        body.append("audio", new Blob(chunks, { type }), type === "audio/webm" ? "label.webm" : "label.ogg");
        await fetch(form.action, { method: "POST", body });
        location.reload();
      };
      recorder.start();
      rec.textContent = "■ Stop";
    });
  });
});
