# Security audit: sign-in, sessions, requests and uploads

Code review of `main` at commit 9678073 (16 December 2026), with fixes on the
`security/hardening` branch. Scope: teacher PINs and lock-out, pupil and device sign-in,
session cookies, cross-site request forgery, response headers, file uploads (elders'
recordings, Kolibri packs), backups and restore. Method: reading the code, writing a failing test
for each finding where possible, then fixing it. Not covered: a penetration test of a real hub,
the tablets' browsers, the Wi-Fi set-up, and the AI layer.

Severity: **High** = children's data exposed or teacher powers taken with modest effort;
**Medium** = needs an unusual situation or gives less; **Low** = hardening.

| # | Finding | Severity | Status |
| --- | --- | --- | --- |
| A1 | PIN lock-out reset to zero after each lock-out | High | Fixed |
| A2 | No limit on one device guessing across teachers | Medium | Fixed |
| A3 | Teacher sessions live 8 hours on a shared tablet, with no idle end | High | Fixed |
| A4 | Changing a PIN did not end existing sessions | Medium | Fixed |
| A5 | Cookies not marked `Secure` over HTTPS | Low | Fixed |
| A6 | No cross-site request check beyond SameSite | Medium | Fixed |
| A7 | No security headers; teacher pages cacheable | Medium | Fixed |
| A8 | Uploads checked by file name only; no request size limit | Medium | Fixed |
| A9 | Reading checks and term reports open to every teacher in the school | Medium | Fixed (own classes plus head teacher) |
| A10 | Restored deletion list could delete files outside the data folder | High | Fixed |
| A11 | Kolibri import could unpack a zip bomb | Low | Fixed |
| A12 | Backups on USB sticks unencrypted and unauthenticated | High | Fixed (school key) |
| A13 | Hub disk unencrypted | High | School's choice at install, shown on the health page |
| A14 | 4-digit PINs | Medium | Mitigated by A1/A2; longer PINs recommended |

## Details

**A1. Lock-out reset.** `check_teacher_pin` set the failure count back to 0 when it locked a
teacher out, so every 15 minutes a pupil got 5 fresh tries: 480 guesses a day, and a 4-digit PIN
fell in about 10 days on average. Now the count is kept until a right PIN or a PIN reset, and
each lock-out doubles: 15 min, 30 min, 1 h, 2 h ... up to 24 h. Guessing half of 10,000 PINs now
takes years. `mashal/core/auth.py`, tested in `tests/security/test_web_security.py`.

**A2. Guessing across teachers.** The teacher list is public on the sign-in page, so one tablet
could try 4 PINs on each teacher in turn without locking anyone. Now a device (its Wi-Fi address)
that fails 20 times in 15 minutes is refused for any teacher, without the PIN being tried.
Kept in memory (`mashal/security/throttle.py`); forwarded-for headers are never trusted.

**A3. Idle sessions.** A teacher who walked away from a tablet left 8 hours of teacher powers
(results, consent, publishing) to whoever picked it up. Sessions now end after 30 minutes
without a page (`MASHAL_TEACHER_IDLE_MINUTES`); each page moves the clock on; the 8-hour
limit never moves. Old cookies without these fields are refused, so everyone signs in again
once after the update.

**A4. PIN change.** Session cookies carry a fingerprint of the PIN hash; a reset by the head
teacher (for example after a PIN was seen) ends every session made with the old PIN.

**A5. Secure cookies.** Over HTTPS (port 8443) all three cookies are now `Secure`, so they are
never sent over plain HTTP. Over HTTP nothing changes.

**A6. CSRF.** All cookies were already `SameSite=Strict`, which modern browsers enforce. Old
tablet browsers may not, and no form had a token. Now every POST, PUT, PATCH and DELETE whose
`Origin` (or, without it, `Referer`) is not the hub's own scheme, name and port is refused with
403; `Origin: null` is refused too. This needs no change to any form. `mashal/security/middleware.py`.

**A7. Headers.** Every response now carries `X-Content-Type-Options: nosniff`,
`X-Frame-Options: DENY`, `Referrer-Policy: same-origin`, a content security policy limited to
the hub (`frame-ancestors 'none'`, `object-src 'none'`, `form-action 'self'`, inline scripts
still allowed for the print buttons and reading-check timer), COOP/CORP `same-origin` and a
permissions policy (microphone for the hub only; no camera or location). HTML sent to a
signed-in teacher gets `Cache-Control: no-store`. HSTS is not sent: it would break the plain
HTTP port that tablets use for set-up.

**A8. Uploads.** Elders' recordings were accepted on their extension alone and served with the
matching audio type. A web page renamed `.mp3` was stored and served. Now the first bytes must
match the type (WebM, Ogg, MP3, MP4/M4A, AAC, WAV) and `nosniff` stops browsers guessing.
Storage names were already random and the size was capped at 60 MB after reading; now any
request over 70 MB (`MASHAL_MAX_UPLOAD_MB`) is refused before it is read, including chunked
bodies.

**A9. Who sees reading results.** Library progress, class pages and opening a device check the
teacher teaches that class (or is the head teacher). Reading checks (`reading_check/roster.py`)
and term reports only check the school, so any teacher could see and add results for any pupil in
the school. Decided by Atif on 16 Dec 2026: a teacher sees reading checks, results and term
reports only for the classes they teach; the head teacher sees the whole school. A teacher who
covers another class is added to it by the head teacher. `reading_check/roster.py`.

**A10. Ledger replay.** After a restore, `retention.replay` deleted every file named in the
backup's deletion list. It refused `..` but not absolute paths, and restore runs as root, so a
tampered backup could delete any file on the hub. Now only relative paths that resolve inside
the data folder, and no links, are deleted. Encrypted backups (A12) also cannot be tampered
with unnoticed.

**A11. Zip bomb.** Kolibri import read `index.html` from a zip without a size limit. It now
skips pages over 5 MB uncompressed.

**A12. Backup encryption.** See [THREAT_MODEL.md](THREAT_MODEL.md) section 4 and
`mashal/security/backup_crypto.py`: AES-256-GCM in 1 MiB authenticated chunks, a per-file key
from the school key, a 150-bit recovery code shown once at install. The health page warns while
backups are unencrypted. `mashal-ops backup-key init|recover|show`.

**A13. Disk encryption.** Decided by Atif on 16 Dec 2026: each school chooses at install,
default on. See the threat model, section 1.

**A14. PIN length.** PINs may be 4 to 8 digits. With A1 and A2 a 4-digit PIN is hard to guess
on the hub, but trivial to crack from a stolen, unencrypted database. Recommend 6 digits for
head teachers; not enforced, because the demo and training use 1234.

## Checked and fine

- PIN hashing: scrypt (n=2^14, r=8, p=1), random salt, constant-time compare.
- Cookie signing: HMAC-SHA256 with a 256-bit per-hub secret, constant-time compare, expiry
  checked; cookies are `HttpOnly`.
- Pupil sign-in is bound to the class the device was opened for, checked on every request.
- Templates autoescape; no raw SQL with user input (table names in ops come from
  `sqlite_master` or are pattern-checked).
- Backup tar extraction refuses absolute paths, `..` and links, and uses the `data` filter.
- Update bundles are verified with Ed25519 before anything is unpacked.

## Continuous checks

`.github/workflows/security.yml`: pip-audit over every locked package (weekly too),
dependency review on pull requests (advisories and GPL/AGPL licences), the ruff `S` (bandit)
rules, and CodeQL for Python and JavaScript. `.github/dependabot.yml` proposes updates.
On 16 Dec 2026 pip-audit found no known vulnerabilities in `uv.lock`.
