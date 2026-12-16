# Screens: testing e-paper and low-end tablets

PLAN.md leaves the reading device open (Android tablet or e-paper reader, with a microphone
headset) until sample devices are tried in Q1 2027. These notes are for that trial. They come
from how the pages are built and from vendor documentation; no device has been measured yet.
Record what you find in the table at the end.

## What the hub already does for weak screens

- **E-paper mode** (`mashal/web/static/display.css`, switched by `display.js`): no animation or
  transitions, no shadows, black on white, borders instead of tints, 48 px touch targets,
  pictures in grey. It is on when the screen reports itself as slow or grey (CSS
  `update: slow` or `monochrome`), or when it is set for that tablet: on
  `/tablet/display-test`, or in the kiosk app's operator menu. Android e-paper tablets may
  report an ordinary screen, so expect to set it by hand.
- **Pashto font** is served by the hub (Noto Naskh Arabic, subset), so every device shows the
  same letters, whatever fonts it has.
- Pages are server-rendered HTML with little script, which suits slow processors.

## Test on each sample device

Open `https://<hub>:8443/tablet/display-test` (or the HTTP address before HTTPS is set up) and
go through the page, then a real story and a practice round with a pupil-sized hand.

1. **Pashto text.** At arm's length, are the dots of ټ ډ ړ ږ ښ ګ ڼ ې ۍ ئ clear at 18 px (the
   body size)? At what size does a struggling Grade 5 reader stop mistaking letters? The
   library's reader has its own bigger-text buttons; check its largest size still fits a line.
2. **Greys.** How many of the eight steps can you tell apart? E-paper shows at most 16 greys
   and many show fewer; if neighbours merge, use e-paper mode.
3. **Touch.** Can a child hit the 44 px square every time? The 32 px one? Note missed taps.
   E-paper touch layers are often less precise near the edges.
4. **Redraw.** Use the black flash and then read the text. Faint ghosts are normal on e-paper;
   heavy ghosts that stay mean the device needs a higher-quality refresh setting for the app.
   Turn pages in a story ten times and note any lag a child would notice (more than about half
   a second).
5. **Sound and microphone.** "Play a tone" through the headset. Then a reading check
   recording, if consent is set up on the demo school: is the voice clear with classroom noise?
6. **Facts table.** Note memory, cores, the browser version and "Storage for offline pages".
   The library keeps each pupil's stories and their recordings; a few hundred MB is plenty,
   under 50 MB is not.
7. **A full lesson.** One battery charge should last a school day with the screen on and
   Wi-Fi connected. Note the battery after 40 minutes of reading.

## E-paper notes

- **Refresh settings are per app on most Android e-paper devices.** BOOX, for example, has HD
  mode (crisp, least ghosting, slower), Speed mode (for browsing) and, on some models, Smooth
  mode, set per app in its control centre (EinkWise), plus a manual full refresh. For Masha'l:
  start with the quality mode for reading; try the faster mode if turning pages feels slow.
  Other makers use different names; record what worked.
- **Turn off the vendor's own "dark mode", "colour boost" or animation filters** for the
  Masha'l app first, then judge e-paper mode on its own.
- **Colour e-paper** (Kaleido and similar) halves the resolution for colour and looks pale:
  judge text sharpness in e-paper mode, which draws in black and white.
- **Scrolling ghosts.** Long stories scroll; on e-paper each scroll step redraws. If this is a
  problem on the chosen device, a paged reader for e-paper mode is a small change to
  `mashal/web/static/library/reader.js` (follow-up, not done).
- **Front light.** Classrooms in Khyber are often dim in winter. Note the front light level a
  child needs, and whether it changes battery life much.
- Kindle-type readers that cannot run Android apps or a modern browser are ruled out.

## Low-end Android tablet notes

- **Android version.** The kiosk app needs Android 8.0 or newer. Android Go tablets work, with
  little memory to spare: the app restarts the page by itself if Android stops the page's
  renderer to free memory.
- **WebView version.** Pages need a WebView from about 2021 or later (Chrome 90+, for CSS
  logical properties and modern service workers). Offline tablets never update it themselves:
  update "Android System WebView" (and Chrome) from the Play Store once while setting a tablet
  up on an internet connection, before it goes to school. Check the version in the facts table.
- **Memory.** 2 GB tablets are workable for one pupil at a time; 1 GB tablets reload pages
  often. A kiosk tablet runs nothing else, which helps.
- **Screens.** Cheap LCD panels often have poor viewing angles: check text when the tablet lies
  flat on a desk and two pupils share it.
- **Headsets.** Use a wired headset with a microphone; Bluetooth adds pairing trouble and
  delay. Check the tablet detects the headset's microphone (some only take three-ring plugs).
- **Storage.** Keep 1 GB free: a full disk stops the WebView keeping pages offline.

## Results

Copy this table into the trial notes for each device.

| Device and model | Android, WebView | Screen (type, size, px) | Pashto readable at | Greys told apart | Missed taps (44 px) | Page turn lag | Battery after 40 min | E-paper mode? | Refresh setting used | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| | | | | | | | | | | |
