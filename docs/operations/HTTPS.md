# HTTPS on the school Wi-Fi (optional)

The hub works over plain HTTP. HTTPS is optional, but pupils' pages can only keep working when
the Wi-Fi drops if they were loaded over HTTPS: browsers allow offline caching (service
workers) only on secure pages.

A school hub has no internet name, so it cannot get a public certificate. Each hub makes its
own small **certificate authority** instead, and each tablet is told once to trust it.

## Why this is safe

- The authority is **name-constrained**: it can only vouch for this hub's own names
  (`<hub name>`, `<hub name>.local`, `mashal.local`) and private network addresses
  (10.x, 172.16-31.x, 192.168.x). Even if the hub were stolen, its key could not be used to
  pretend to be Google, a bank or any other website. A test proves this.
- The secret key (`tls/ca.key`) never leaves the hub and is readable only by the hub's account.
  Tablets get only the public certificate.
- When setting up a tablet, the operator checks a fingerprint on the hub's own screen, so a
  stranger on the Wi-Fi cannot slip in a different certificate.

## Switching it on (once per hub)

1. `sudo mashal-ops tls init`. It finds the hub's Wi-Fi address; give it with
   `--ip 192.168.4.1` if the hub has a fixed one. (`install.sh --https` does this step.)
2. Restart the hub. It now answers on `https://<hub name>.local:8443/` as well as on
   `http://...:8000/`.
3. `mashal-ops tls show` prints the fingerprint. Write it on the hub's label.

## Setting up each tablet (two minutes)

On the tablet, open `http://<hub name>.local:8000/ops/enrol` and follow the page:

1. Check that the fingerprint on the page matches the one `mashal-ops tls show` prints.
2. Android: download the certificate, then Settings, search "CA certificate", Install anyway,
   choose `mashal-hub-ca.crt`.
   iPad: download the profile in Safari, Settings, Profile Downloaded, Install, then Settings,
   General, About, Certificate Trust Settings, and switch the hub on.
3. Open `https://<hub name>.local:8443/` and add it to the home screen.

With the Masha'l kiosk app on the tablet, use the app's own set-up instead: it finds the hub,
shows the fingerprint to compare and installs the certificate ([TABLET.md](../TABLET.md)).

## Looking after it

- The hub certificate lasts 800 days (Apple's limit is 825). The health page warns 30 days
  before it ends. `sudo mashal-ops tls renew` makes a new one from the same authority, so
  tablets need nothing. Renew too if the hub's Wi-Fi address changes.
- The authority lasts 10 years. Replacing it (`tls init --force`) means setting up every tablet
  again.
- Moving to a new hub: copy the old hub's `tls/` folder (on a stick that is then wiped) to keep
  the tablets working, and give the new hub the same name. Otherwise set the tablets up again.
- `MASHAL_HTTPS=0` in `mashal.env` switches HTTPS off without deleting anything.
