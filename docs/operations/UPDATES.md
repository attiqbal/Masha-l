# Signed offline updates

Updates reach schools on a USB stick. A school hub installs an update only if the district
hub signed it, so a stick that was changed on the way, or an update from anyone else, is refused.

## At the district hub (once)

`mashal-ops update keygen --out /secure/district.key` makes the signing key. The `.key` file is
secret: keep it on the district hub and on one offline copy, never on a stick that goes to a
school. The `.pub` file goes in every school hub's `keys/` folder (the install kit does this).

## At the district hub (each release)

1. Test the release on the district hub (it is also the spare hub).
2. Make the release folder: `VERSION`, `wheels/` (from `ops/make-kit.sh`), and optionally
   `bin/migrate` for a database change.
3. `mashal-ops update build --source <folder> --version 1.2.0 --key /secure/district.key
   --out /Volumes/<stick> --notes "What changed, in one line"`.

## At the school

1. Plug in the stick. `sudo mashal-ops update find` lists the updates on it.
2. `sudo mashal-ops update verify /Volumes/<stick>/mashal-update-1.2.0.mup` checks it.
3. `sudo mashal-ops update install /Volumes/<stick>/mashal-update-1.2.0.mup` and type
   `INSTALL`.

The install checks the signature and checksum, takes a safety copy of the data, installs the new
version beside the old one, runs its database step, and switches over. If the database step
fails, the data is put back and the old version keeps running. An older version than the one
running is refused (use rollback for that).

## Rollback

- `sudo mashal-ops update rollback` goes back to the previous version and keeps the data.
- `sudo mashal-ops update rollback --with-data` also puts back the data from just before the
  update. Anything entered since is lost; use it only when the update damaged the data.

## How the signature works

The bundle's `manifest.json` names the version and the SHA-256 of the payload; `manifest.sig`
is an Ed25519 signature of that manifest. Hubs check it with a small standard-library
implementation (`mashal/ops/ed25519.py`, tested against the RFC 8032 test vectors), so checking
an update needs no extra package.
