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
