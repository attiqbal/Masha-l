# Masha'l tablet app

A small Android app that turns a cheap tablet into a Masha'l reading device: one full-screen
WebView that opens only the school hub. The hub's website is the whole app; this wrapper adds
what a browser cannot do on its own.

- **Finds the hub** on the school Wi-Fi by mDNS (`_mashal._tcp`, advertised by
  `mashal/ops/mdns.py`), and follows it if its address changes.
- **Handles the hub's own certificate authority.** The operator compares the fingerprint with
  the hub's label once; as device owner the app then installs the certificate itself (on
  Android 11+ nothing else can, short of Settings). The app accepts only an authority with
  name limits that reach no further than the school network, and checks those limits with its
  own code (`NameRules`), because neither Java nor every Android version applies them to a
  trust anchor.
- **Locks the tablet to the hub.** Pages, pictures and scripts may come only from the hub's one
  address; certificate errors are never clicked through; no downloads, file pickers, location
  or new windows; the microphone only for the hub's pages. As device owner it is also the home
  screen and the only app.
- **Keeps nothing of its own.** Pupil data stays in the hub's pages and the WebView storage, as
  in any browser. The app stores the hub address, its certificate and the operator PIN's hash,
  and excludes them from backups. WebView usage reports and Safe Browsing look-ups are off.

A Trusted Web Activity was considered and not chosen: it needs Chrome on the tablet and a
public domain with Digital Asset Links, which a school hub does not have, and it cannot lock
the device. Operator set-up is in [docs/TABLET.md](../docs/TABLET.md); screen testing in
[DISPLAY.md](DISPLAY.md).

## Layout

```
tablet/android/
  settings.gradle.kts      the two modules; -PcoreOnly=true leaves out the Android one
  hubcore/                 plain Java, no Android: hub adverts, the CA and name-limit check,
                           the URL lock, the operator PIN. Unit tests run on any JDK.
  app/                     the Android app: MainActivity (kiosk WebView), SetupActivity,
                           HubFinder (NsdManager), Kiosk (device owner), AdminGate (PIN menu)
```

The test certificates in `hubcore/src/test/resources/certs` were made by the hub's own
`mashal-ops tls init`. They are certificates only; no private key is in the repository.

## Building

Needs JDK 17 or newer, and for the app the Android SDK (platform 36, build tools 36) with
`ANDROID_HOME` set, or a `local.properties` with `sdk.dir=...`. The Gradle wrapper downloads
Gradle 9.6 and the Android Gradle plugin 9.5.

```
cd tablet/android
./gradlew -PcoreOnly=true test      # the shared logic only: no Android SDK needed (CI runs this)
./gradlew :app:assembleDebug        # app/build/outputs/apk/debug/app-debug.apk
./gradlew :app:assembleRelease      # signed only if a signing key is configured (below)
```

The "Tablet APK" workflow in GitHub Actions (run it by hand) builds the debug APK on GitHub's
runners and attaches it to the run.

### Signing (district hub only)

Release builds must be signed, and every update must be signed with the same key, or tablets
refuse it. The key never goes into git (`*.jks`, `*.keystore` and `keystore.properties` are
ignored). Make it once, on the district hub, and keep a copy offline with the update signing
key ([UPDATES.md](../docs/operations/UPDATES.md)):

```
keytool -genkeypair -v -keystore /secure/mashal-tablet.jks -alias mashal-tablet \
  -keyalg EC -groupname secp256r1 -validity 10000
```

Then either write `tablet/android/keystore.properties` (git-ignored):

```
storeFile=/secure/mashal-tablet.jks
storePassword=...
keyAlias=mashal-tablet
keyPassword=...
```

or set `MASHAL_KEYSTORE_FILE`, `MASHAL_KEYSTORE_PASSWORD`, `MASHAL_KEY_ALIAS` and
`MASHAL_KEY_PASSWORD` for the build.

## Installing on a tablet

```
adb install app/build/outputs/apk/release/app-release.apk
adb shell dpm set-device-owner org.mashal.tablet/.KioskAdmin     # only on a tablet with no accounts
```

`set-device-owner` fails if the tablet has any account (Google or other) or was set up with a
work profile: reset it and skip accounts. To take the app off a tablet: operator menu, "Remove
kiosk control", then uninstall it as usual. A factory reset also removes it.

Updating the app later: `adb install -r` with an APK signed by the same key. Tablets never
update themselves from the internet.

## Testing without tablets

- An Android emulator on the same machine as a development hub: in the emulator the host is
  `10.0.2.2`, so type `10.0.2.2:8000` at the "Pick the hub" step. mDNS does not cross into the
  emulator. Device owner works on an emulator image without a Google account
  (`adb shell dpm set-device-owner ...`).
- Run a development hub with HTTPS: `MASHAL_HOME=./demo-home uv run mashal-ops tls init --ip 10.0.2.2`
  then `MASHAL_HOME=./demo-home uv run mashal-ops serve`.

## What is not done yet

- Not yet run on real tablets: the app was compiled against the Android 16 framework and its
  shared logic is unit-tested, but nobody has set up a tablet with it. The first sample-device
  tests (PLAN.md, Q1 2027) should go through [DISPLAY.md](DISPLAY.md) and the set-up above.
- The pupil-facing messages in Pashto (`values-ps`) are developer-written drafts, like all
  Pashto in Masha'l, and need a native speaker.
- Enrolment by QR code (Android's device-owner provisioning) would save the adb step; it needs
  the APK on a local web server and is left for later.
