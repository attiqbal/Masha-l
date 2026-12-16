# Backup and restore

## What a backup holds

One file, `mashal-backup-<hub>-<date and time>.tar`:

- `mashal.db`: all the school's data (content, classes, reading-check results). It is copied
  with SQLite's online backup, so the school can keep working while it runs.
- `media/`: story audio and teachers' recordings. Pupils' reading recordings only with
  `--with-pupil-audio`.
- `deletions.jsonl`: the ids (never names) of records the clean-up deleted. See below.
- `manifest.json`: a checksum for every file and the row count of every table.

Every backup is read back and checked before the command says it is done. A damaged or
tampered file is refused by `verify`, `restore` and `restore-test`.

## Encryption

Backups are encrypted with the school's backup key, so a lost stick gives nothing away. The
installer makes the key (`sudo mashal-ops backup-key init`) and shows a **recovery code** once:
30 letters and digits in 6 groups. Write it on the backup-key card, seal it in an envelope and
give it to the district hub. Never keep it with the hub or the sticks.

Encrypted backups end in `.tar.enc`. On the same hub nothing changes: backup, verify and restore
open them by themselves. On a **new hub** (the old one lost or stolen), first give it the key:
`sudo mashal-ops backup-key recover --from /Volumes/<stick>/mashal-backup-....tar.enc` and type
the recovery code. Older backups made before the key existed (`.tar`) still restore as before.
The health page warns while a hub has no backup key.

## Where backups are kept

| Copy | When | Where | Kept |
| --- | --- | --- | --- |
| USB backup | weekly, by the operator | the school's USB sticks | newest 10 on each stick |
| Nightly copy | 02:30 every night | the hub's own disk (`data/backups`) | 7 nights |
| Safety copy | before every restore and update | `data/backups` | 35 days |

The copies on the hub do not survive losing the hub. Only the USB stick does: that is why the
health page counts only USB backups.

## Restore

1. `sudo mashal-ops verify /Volumes/<stick>/mashal-backup-....tar` (changes nothing).
2. `sudo mashal-ops restore /Volumes/<stick>/mashal-backup-....tar` and type `RESTORE`.

It stops the app, takes a safety copy of what is there now, puts the backup in place, deletes
again anything the clean-up deleted after that backup was taken (from the deletions list), and
starts the app. Everything entered since the backup was taken is lost. If you restored the wrong
file, restore the safety copy from `data/backups` the same way.

A hub with a backup key restores only encrypted backups (`.tar.enc`): a plain `.tar` could have
been made by anyone. To restore the school's own plain backup from before the key was made, add
`--allow-unencrypted`, and only when you know where the file came from.

## Moving to a new hub

Install the new hub from the kit, back up the old one with `--with-pupil-audio`, and restore
that backup on the new hub. Then wipe the old hub's disk.
