# District sync: class results by USB

Each term the district wants to know how the pilot classes are doing, without any child's
data leaving the school. The school hub writes a small **summary file** to a USB stick, and the
district hub collects them into one table.

## What leaves the school, and what does not

| In the file (per class) | Never in the file |
| --- | --- |
| Pupils on roll, by girls and boys | Names, pupil ids, photos, recordings |
| How many were checked, and band counts | Any single pupil's result |
| Median words correct per minute: first and latest check, latest for girls and for boys | Teachers' notes |
| Reading-device minutes for girls and for boys (equal access) | Which pupil used a device |
| Number of practice answers and the share correct | Answers themselves |
| Per school: content published; AI drafts made and published | Content text |

Small numbers can point to a child, so any count from 1 to 4 is written as `<5`, and a median
or a minutes total is left out when fewer than 5 pupils are behind it. Each file is signed with
the school hub's own key, so the district can tell it came from that hub unchanged.

## At the school (each term)

1. Plug in the district's stick.
2. `sudo mashal-ops sync export --from 2027-09-01 --until 2027-12-20`
   (by default: the last 12 months up to today).
3. The file `mashal-sync-<hub>-<date>.json` is plain text: the head teacher can open it and see
   exactly what is going.

The first time, run `mashal-ops sync key` and give the district the short check code it prints
(by phone or on paper, not on the stick).

## At the district hub

1. `mashal-ops sync import /Volumes/<stick>/mashal-sync-*.json`.
   A school's first file needs `--trust-new`; check its key code with the school first.
   A file that was changed after export, or that claims to be from a hub with another key, is
   refused.
2. `mashal-ops sync report --out district-2027-term1.csv` gives one row per school and class,
   for the steering group and the evaluation team.

The district keeps only the newest file from each hub.

## The district dashboard

On the district hub, a head teacher account can open **`/ops/district`** in a browser
(`https://<district-hub>:8443/ops/district`). It shows:

- **USB stick**: every sync file on the plugged-in stick, each checked before anything is
  imported: new, already imported, older than the one held, from a hub not registered yet, or
  refused (changed after export). One button imports the new files from registered hubs.
  A hub's first file is never imported from the page: check its key code with the school, then
  use `mashal-ops sync import FILE --trust-new` at the command line.
- **By grade**: classes, girls and boys on roll, pupils checked, reading bands, the middle of the
  classes' own medians at the first and latest check, and how many classes give girls clearly
  less device time than boys (under 80% of the boys' minutes per pupil).
- **By class**: the same per class, with the change in median words correct per minute.
- **Schools**: each school's period, when its file was made, and what content and AI drafts it
  published. A file older than 120 days is marked, so the district can ask for a new one.

A total that includes a "<5" cell is shown as a range ("7 to 10"), never as one number, so
adding classes up cannot undo the schools' small-number protection. Each held file's signature is
checked again every time the page loads; a file changed on the district hub is listed as a
problem and not counted. The page has a CSV download, the same as `mashal-ops sync report`.
