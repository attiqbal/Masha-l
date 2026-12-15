# Data retention

The hub deletes what the school no longer needs, every night at 02:30. Until the school has
agreed the periods below (with its village advisory council), the clean-up only **reports** what
it would delete. To switch deleting on, set `MASHAL_RETENTION_APPLY=1` in `mashal.env`.

## Proposed periods

These are proposals, for each school to confirm. Change them in `MASHAL_HOME/retention.json`
(same format as `DEFAULT_RULES` in `mashal/ops/retention.py`).

| What | Deleted after | Why |
| --- | --- | --- |
| Pupils' reading recordings (`data/media/pupil_recordings`) | 30 days | A safety net: the reading check deletes its audio as soon as the check ends. Never published, never used to train a model. |
| AI call log (no content, only timings and errors) | 180 days | For the AI release tests and fault finding. |
| Hub logs | 90 days | Fault finding. |
| Safety copies on the hub | 35 days | The USB backups are the real backups. |

Reading-check results (words correct per minute) are school records and are not deleted by this
job. Neither is content: every version, including AI drafts that teachers turned down, stays in
the content history. Elders' recordings belong to the village and are never deleted by the hub on its own.

## Commands

- `sudo mashal-ops retention` shows what would be deleted now.
- `sudo mashal-ops retention --apply` deletes it now.

## Backups and deleted data

Each deletion is written to a list of ids and file paths (no names). When a backup is restored,
the list is replayed, so something deleted after that backup was taken does not come back.
