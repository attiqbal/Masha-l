# Hub care: the operator's guide

For the two local operators at each school. Every task here is one command, typed in the
Terminal on the hub. Each command explains what it is doing and asks before it changes
anything that cannot be undone.

## Every morning (one minute)

Open the health page on any device on the school Wi-Fi: `http://<hub name>:8000/ops/health`.
Every line should say **OK**. A line that says **Check soon** or **Act now** tells you what to do
in one sentence. If you are not sure, call the district hub.

| Line | What it watches |
| --- | --- |
| App | the school website answers |
| Database | the data file is readable and not damaged |
| Disk space | room for recordings and backups |
| USB backup | a backup was taken to a USB stick in the last week |
| Restore test | the last backup was checked and can be restored |
| Data clean-up | the nightly clean-up ran |
| Clock | the hub's date and time look right (an offline hub can lose the time) |
| Software | which version runs, and whether it was rolled back |
| HTTPS | whether the hub's certificate is valid (optional) |
| AI | off, on, or paused after errors (the school works the same without it) |

## Every Friday: back up to the USB stick

1. Plug in the school's backup stick (keep two, and swap them each week; keep one at home or
   in the head teacher's office, never next to the hub).
2. Type `sudo mashal-ops backup`.
3. Wait for **"Checked: the backup reads back correctly."** Unplug the stick.

Pupils' reading recordings are not copied, on purpose: they stay on the hub only as long as the
teacher needs them. To copy them too (for example before replacing the hub), add
`--with-pupil-audio`.

## Once a month: restore test

`sudo mashal-ops restore-test --from /Volumes/<stick name>`. It proves the newest backup on the
stick can be restored, without changing anything on the hub. The hub also tests its own
nightly copy every night.

## When something has gone wrong

- **Restore a backup**: [BACKUP_RESTORE.md](BACKUP_RESTORE.md).
- **An update went wrong**: `sudo mashal-ops update rollback` ([UPDATES.md](UPDATES.md)).
- **A pupil's data may have been seen by someone it does not belong to, or the hub was lost or
  stolen**: [INCIDENT_RESPONSE.md](INCIDENT_RESPONSE.md). Call the district hub the same day.

## Installing a hub

On a new Mac mini, with the install kit on a USB stick:
`sudo /Volumes/<stick>/ops/install.sh --kit /Volumes/<stick>/kit --https`. It needs no internet.
Running it again is safe. The district hub makes kits with `ops/make-kit.sh`.

The installer sets the Mac mini never to sleep and to switch itself back on after a power cut,
and the school website starts by itself at boot. The nightly job runs at 02:30; if the hub was
off then, it runs the next night, and the health page shows the gap.

The installer also asks whether to turn on disk encryption (the school decides; see
[the threat model](../security/THREAT_MODEL.md)) and makes the backup key: write down the
recovery code it shows ([BACKUP_RESTORE.md](BACKUP_RESTORE.md)).

With `--https`, tablets need a one-time set-up: [HTTPS.md](HTTPS.md).
