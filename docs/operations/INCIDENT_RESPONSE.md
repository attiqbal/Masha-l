# Incident response

For operators, head teachers and the district hub. Keep a dated note of every incident, even a
small one: what happened, which data, what you did. Review this page once a year and after every
incident.

## Levels

| Level | Example | First response |
| --- | --- | --- |
| 1: children's data at risk | The hub or a backup stick is lost or stolen; someone saw records that are not theirs; a recording was shared | Start now, whatever the hour |
| 2: something is wrong | A wrong passage was published; a reading-check score looks wrong; the AI drafted something harmful | The same day |
| 3: the hub is down | The website does not load; the hub will not start | The same day |

## Level 1: children's data at risk

1. **Stop it.** If a device or account is misused, switch the hub's Wi-Fi off. If a stick is
   lost, note which backups were on it (the file names give the dates) and whether they were
   encrypted (`.tar.enc`). If a PIN may have been seen, or the hub was stolen, the head teacher
   resets every teacher's PIN on the new or recovered hub: that also ends their sessions.
2. **Keep the evidence.** Do not wipe anything. Take a USB backup if the hub still works.
3. **Tell the head teacher and the district hub the same day.** The district hub tells the
   project lead and the district steering group.
4. **Work out what and who:** which records, which pupils, which dates.
5. **Tell the families affected** through the head teacher, in person where possible: what
   happened, what data, what has been done. The village advisory council is told that an
   incident happened; it does not see the records.
6. **Follow the law and the school charter.** The project lead checks what Pakistani law and the
   education department require, and reports where required.
7. **Fix the cause, then write it up:** timeline, cause, what changed.

## Level 2: wrong content or a wrong score

Published content is never edited in place. Retire the item and publish a corrected version
(two teachers approve it). A wrong score: the scoring method is versioned and stored with each
result, so re-score under a corrected version; old results are kept and the new one is added.
If the AI drafted something harmful, switch the AI off (`MASHAL_AI_ENABLED=0` in `mashal.env`,
then restart) and tell the district hub. AI drafts never reach pupils without teacher approval.

## Level 3: the hub is down

Check the health page or `sudo mashal-ops health`. If an update caused it,
`sudo mashal-ops update rollback`. If the data is damaged, restore the newest USB backup
([BACKUP_RESTORE.md](BACKUP_RESTORE.md)). If the hub itself is broken, the district hub's spare
takes its place: install it from the kit and restore the school's newest backup.

## Contacts

Fill in for each school: head teacher, the two operators, the district hub, the project lead.
