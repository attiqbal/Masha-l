# Pupils' tablets

Each school has a few shared reading devices on the school Wi-Fi. They open the hub's website;
nothing on them needs the internet. There are two ways to set one up:

| | Kiosk app (recommended) | Home-screen web app |
| --- | --- | --- |
| What it is | The Masha'l Android app (`tablet/android`) | Chrome's "Add to home screen" |
| Finds the hub by itself | Yes (mDNS), and follows it if its address changes | No: the address is typed once |
| Keeps pupils inside Masha'l | Yes, as device owner: no other apps, no settings, no internet | No |
| Hub certificate | Installed by the app (device owner) or with its help | By hand ([HTTPS.md](operations/HTTPS.md)) |
| Works for iPads | No | Yes (Safari, Add to Home Screen) |

Both need the hub's HTTPS switched on for pages to keep working when the Wi-Fi drops
([HTTPS.md](operations/HTTPS.md)). Give the hub a fixed address on the school Wi-Fi if you
can: the tablet's class sign-in and kept pages belong to the address it was opened at.

## Kiosk app: setting up a tablet (ten minutes, once)

Before you start: the hub is on, HTTPS is switched on (`sudo mashal-ops tls init`), and you
have the fingerprint from the hub's label (`mashal-ops tls show`).

1. **Reset the tablet** to factory settings and skip every account (no Google account: device
   owner can only be set on a tablet without accounts). Join the school Wi-Fi.
2. **Install the app and make it device owner**, from a laptop with the APK and `adb`
   (district hub job; see [tablet/README.md](../tablet/README.md)):
   `adb install mashal-tablet.apk` then
   `adb shell dpm set-device-owner org.mashal.tablet/.KioskAdmin`.
3. **Open Masha'l** on the tablet. Choose the operator PIN (4 to 8 digits, not 1234). Write it
   in the school's operator book, never on the tablet.
4. **Pick the hub** from the list. If it is not listed after a few seconds, type its address
   (for example `192.168.4.1`).
5. **Compare the fingerprint** on the screen with the hub's label, pair by pair. Only if they
   are the same, tap "They are the same". If not: stop, and call the district hub (something on
   the Wi-Fi may be pretending to be the hub).
6. The app installs the hub's certificate and opens the hub. A teacher then opens the device
   for a class (Teacher sign-in, Open this device for a class), as on any device.

Without device owner (step 2 skipped) the app still works and still opens only the hub, but a
pupil can leave it with the Back and Overview buttons held together, and step 6 asks you to
install the certificate in Settings yourself.

### Operator menu

Tap the top corner (top left; top right on a tablet set to Pashto) five times quickly, then give the
PIN. From the menu you can reload, set the screen mode (e-paper, normal, automatic), change the
hub, leave the kiosk to open Settings, or remove kiosk control before uninstalling the app.
Five wrong PINs lock the menu for a minute.

### When something goes wrong

| The tablet shows | What to do |
| --- | --- |
| "The school hub cannot be reached" | Check the hub is on and the tablet is on the school Wi-Fi. Kept pages still open for a signed-in pupil. The app retries every 15 seconds. |
| "This tablet is not set up for the school hub yet" | The tablet does not trust the hub's certificate: run the set-up again (operator menu, Change hub). After `tls init --force` on the hub every tablet needs this. |
| "This tablet belongs to another school hub" | The hub at this address has a different certificate. If the hub was replaced without its `tls/` folder, set the tablet up again. |
| Pages fail after the hub's address changed | Run `sudo mashal-ops tls renew` on the hub (the certificate names the address), then restart the hub. |

## Home-screen web app

On the tablet, follow [HTTPS.md](operations/HTTPS.md) to trust the hub, open
`https://<hub address>:8443/`, then Chrome's menu, **Add to home screen** (iPad: Safari, Share,
Add to Home Screen). It opens full screen with the Masha'l icon.

## Choosing tablets and screens

Open `/tablet/display-test` on a sample device before buying more. It shows Pashto text at six
sizes, eight greys, touch targets and a redraw test, and lists what the device reports about
its screen, memory and offline storage. What to look for, and notes on e-paper screens, are in
[tablet/DISPLAY.md](../tablet/DISPLAY.md).

## What the hub serves for tablets

- `/manifest.webmanifest` and `/static/tablet/` icons: the home-screen app.
- `/tablet/hub.json`: the hub's name, software version, HTTPS port and certificate fingerprint.
  Public facts only; no school or pupil data.
- An mDNS advert (`_mashal._tcp`) from the start-at-boot job `org.mashal.mdns` (macOS) or
  `mashal-mdns.service` (Linux, needs `avahi-utils`). It carries the same public facts. After
  `tls init` or `tls renew`, restart the hub so the advert carries the new fingerprint.
