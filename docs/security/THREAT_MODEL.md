# Threat model

What could go wrong with children's data on a Masha'l hub, who could cause it, and what stops
it. Read with [AUDIT.md](AUDIT.md) (what was checked and fixed), [DPIA.md](DPIA.md) and
[PRIVACY_NOTICE.md](PRIVACY_NOTICE.md). Review it once a year, after every incident, and before
any feature that adds a new kind of data or a new way for data to leave the hub.

Status: draft, 16 December 2026. Nothing here has been tested by an outside reviewer yet.

## What we protect

| Asset | Where it lives | Why it matters |
| --- | --- | --- |
| Class lists: pupils' names, sex, class | `data/mashal.db` | Identifies children by school and village. |
| Guardian consent records, guardians' names | `data/mashal.db` | Shows who agreed to what. |
| Reading-check results (words correct per minute, bands, error positions) | `data/mashal.db` | A child's school record; could be used to label a child. |
| Practice answers, reading events | `data/mashal.db`, the tablet's local storage until synced | Shows what one child did and when. |
| Pupils' reading recordings | `data/media/pupil_recordings` (normally deleted at once) | A child's voice. Never published, never used to train a model. |
| Elders' recordings, speakers' names, witnesses | `data/media/elder_stories`, `data/mashal.db` | Belong to the village; published only with the speaker's and council's agreement. |
| Teacher PINs (scrypt hashes), session-signing secret | `data/mashal.db`, `data/secret_key` | Whoever has them acts as a teacher. |
| Backup key | `MASHAL_HOME/keys/backup-key.json`; the recovery code on paper | Opens every USB backup. |
| Update signing key | the district hub only, offline | Whoever has it can push code to every hub. |
| HTTPS certificate authority key | `MASHAL_HOME/tls` | Could impersonate the hub to tablets (name-constrained to hub names and private addresses). |

## Who might cause harm

- **A curious or mischievous pupil** with a shared tablet: tries to see another child's work,
  guess a teacher's PIN, or change scores.
- **A family member or villager** on the school Wi-Fi.
- **A thief** who takes the Mac mini, a tablet, or a USB backup stick. Theft of hardware for its
  resale value is the most likely serious event.
- **An insider**: a teacher or operator who looks at records they have no reason to see, or
  copies the class list.
- **Someone with power over the school** (local officials, armed groups, family members in a
  dispute) who wants to know which girls attend, or wants a recording. In the merged districts
  this is a real risk for girls' education and must shape what we record at all.
- **A remote attacker**: unlikely, because the hub is offline, but tablets may go online
  elsewhere, and an update bundle or content pack could carry something.
- **Ourselves**: a developer bug, an AI feature that misbehaves, or a well-meant export that
  carries more than it should.

## Trust boundaries

1. Tablet browser ↔ hub, over the school Wi-Fi (HTTP on 8000, HTTPS on 8443 once set up).
2. Hub ↔ USB stick (backups, district sync files, update bundles, content packs).
3. School hub ↔ district hub (only signed class totals, by USB).
4. Hub ↔ the local AI model process (loopback only).
5. People ↔ hub: who holds the PINs, the hub password, the recovery codes.

## Scenarios and controls

### 1. A stolen hub

| Threat | Control | Left over |
| --- | --- | --- |
| Thief reads the database and recordings from the disk | **Full-disk encryption, the school's choice at install** (FileVault on macOS; LUKS on Linux). The installer asks, records the answer, and the health page shows a warning for "off" and a failure if a school chose "on" but the disk is not encrypted. | A school that chooses "off" accepts that a stolen hub exposes its records. With "on", after a power cut that empties the battery the head teacher must type the hub password before the site returns. |
| Thief cracks teacher PINs from the database | PINs are scrypt-hashed, but a 4-digit PIN falls to an offline search in seconds. Only disk encryption protects them. | Change every PIN after a theft (INCIDENT_RESPONSE.md). |
| Thief takes the hub *and* the backup key | The key file sits on the hub and is protected only by disk encryption. Backup encryption protects sticks, not the hub. | As above. |
| The hub is kept in the open | Lockable cabinet is in the kit budget. | |

### 2. Shared tablets

| Threat | Control |
| --- | --- |
| A pupil picks another child's name | By design pupils have no password (Grade 5-6 children, shared devices). A pupil can only pick a name from the class the teacher opened the device for, and pupil pages show only that pupil's own practice and reading. Results and other children's records are teacher-only. |
| A teacher forgets to sign out on a tablet | Opening a device for a class signs the teacher out. A teacher session now ends after **30 minutes without a page** (`MASHAL_TEACHER_IDLE_MINUTES`) and after 8 hours at most. Teacher pages are sent `Cache-Control: no-store` so Back does not show them. |
| Pages of one pupil stay on the tablet for the next | The library's service worker keeps pages per pupil and forgets them on sign-out or switch; elders' audio is never cached. The outbox in local storage holds unsent answers (no names) until the hub has them. |
| A pupil guesses a teacher PIN | Five wrong PINs lock that teacher out for 15 minutes; each further lock-out doubles, up to a day. One device that fails 20 times in 15 minutes, across any teachers, is refused for a while. See AUDIT.md for the numbers. |
| A pupil locks a teacher out on purpose | The head teacher can reset a PIN, which also clears the lock-out and ends old sessions. |

### 3. The school Wi-Fi

| Threat | Control | Left over |
| --- | --- | --- |
| Someone sniffs cookies or PINs over plain HTTP | HTTPS on 8443 with the hub's own certificate authority; cookies are marked `Secure` when set over HTTPS. WPA2 on the access point. | Plain HTTP stays on for setting up tablets. Teachers should sign in over HTTPS; making that compulsory is a follow-up. |
| A page elsewhere makes a tablet post to the hub (CSRF) | Cookies are `SameSite=Strict`, and the hub refuses any state-changing request whose `Origin` or `Referer` names another site. | Requests with neither header pass (non-browser tools). |
| Clickjacking, content sniffing, injected scripts | `frame-ancestors 'none'`, `X-Frame-Options: DENY`, `nosniff`, a content security policy that only allows the hub itself. Jinja2 escapes all output. | Inline scripts are still allowed by the policy; moving them to files would allow a stricter one. |
| A huge upload fills the disk or memory | Requests over 70 MB (`MASHAL_MAX_UPLOAD_MB`) are refused before they are read. | |
| DNS rebinding from an internet page | Cookies are bound to the hub's own name, so a rebound page has no session. | Unauthenticated pages (pupil name list for an opened device) could be read. Low risk offline. |

### 4. USB sticks: backups, sync and updates

| Threat | Control |
| --- | --- |
| A lost backup stick | **Backups are encrypted** (AES-256-GCM, a key per school, a 150-bit recovery code on paper kept by the district hub). A stick alone gives nothing away. Plain tar is written only to the hub's temporary folder, never to the stick. |
| A tampered backup is restored | Encryption is authenticated, so a changed, reordered or cut-off backup fails to open. A hub that has a backup key refuses unencrypted backups (anyone can make one) unless the operator says `--allow-unencrypted` for the school's own old backups (AUDIT.md, B7). The deletion list in a restored backup can no longer delete files outside the data folder. |
| A forged update | Update bundles must be signed (Ed25519) by a district key listed in `MASHAL_HOME/keys`. |
| A stick shows one file to the check and another to the install | Updates, backups and district sync files are copied onto the hub (or read once into memory) and the check and the use read that same copy (AUDIT.md, B6-B8). |
| District sync reveals a child | Sync carries signed class totals only, with counts of 1-4 shown as "<5". |
| A content pack carries a zip bomb or path tricks | Kolibri import reads only `index.html`, refuses files over 5 MB and paths outside the channel folder, and imports as drafts for teachers to review. |
| A USB stick carries malware to the hub | The hub never runs anything from a stick except a signed update. |

### 5. Recordings

| Threat | Control |
| --- | --- |
| A pupil's reading recording is kept or shared | Recording is off until a guardian's `reading_recording` consent; the audio is deleted when the check ends; a 30-day clean-up catches anything left; pupil audio is left out of backups unless asked for. |
| An uploaded "recording" is really a web page or program | The file must start the way its audio type requires, it is stored under a random name, and it is served with its audio type and `nosniff`. |
| An elder's story is published without agreement | Publication needs the speaker's agreement and the council date; withdrawal deletes the file and records it in the deletion list. |

### 6. Insiders and the AI

| Threat | Control |
| --- | --- |
| A teacher browses records they do not need | Library progress, class pages, reading checks, term reports and maths progress are limited to a teacher's own classes; head teachers see the whole school (AUDIT.md, A9, B3). There is no log of who viewed what yet (follow-up). |
| The AI labels or ranks a child | Code, not AI, scores every reading check; AI never marks, ranks or labels a child; AI drafts need two teachers. |
| AI sends data out | AI runs on the hub only, on loopback; it is off until its release test passes. |

### 7. Supply chain and code

Dependencies are pinned in `uv.lock`, checked weekly and on every pull request against known
advisories (pip-audit), new dependencies are reviewed for advisories and licences, and the code
is scanned by the ruff security rules and CodeQL. Dependabot proposes updates. Update bundles
ship the exact wheels a kit was built with.

### 8. Many tablets at once

| Threat | Control |
| --- | --- |
| A full class of tablets comes back on the Wi-Fi and syncs together | Requests that change data take turns for SQLite's one write lock, in the event loop, so they queue instead of failing; people pressing buttons go before tablets' background syncs; a write that waits more than 30 s gets 503 and the tablet keeps its outbox (AUDIT.md, B5). Load test: 40 tablets and 5 teachers, no errors. |
| A burst of PIN guesses sent all at once | Sign-ins take the same turns, so the lock-out count is exact (AUDIT.md, B1). |

## Things we chose not to defend against

- A person with physical access to an **unlocked, running** hub and the admin password.
- A nation-state attacker.
- A pupil who locks a teacher out on purpose with wrong PINs (up to a day). The head teacher
  can reset the PIN, which ends the lock-out.
- Very old tablet browsers that send neither `Origin`, `Referer` nor `Sec-Fetch-Site` on a
  form post: a page elsewhere could then post to the hub with a teacher's cookie. Current
  Android WebView and Chrome send them; the school tablets run the Masha'l app on WebView.
- Pupils pretending to be classmates on a tablet opened for their class: the cost of PINs for
  10-year-olds on shared tablets is higher than the harm, because pupils cannot see scores.

## Follow-ups

1. Make teacher sign-in HTTPS-only once every school's tablets trust the hub.
2. An access log for teacher views of pupil records, kept on the hub, shown to the head teacher.
3. Move inline scripts into files and drop `'unsafe-inline'` from the content security policy.
4. An outside security review before the first pilot school (budget line).
5. Close a tablet's class session when the teacher who opened it is deactivated (today it ends
   at the end of the day).
6. Pin the hub's own names in the `Host` header (DNS rebinding); needs the list of names each
   school's tablets use.
7. Decide whether `sex` needs to be recorded at all at school level, given the risk to girls
   (it is needed for the evaluation's gender breakdown; the district sees totals only).
