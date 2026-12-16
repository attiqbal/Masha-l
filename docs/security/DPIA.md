# Data protection impact assessment (draft)

Masha'l offline reading hubs, year one pilot (June 2027 to May 2028), Grade 5-6 pupils in
Khyber district, Khyber Pakhtunkhwa, Pakistan.

Draft 0.1, 16 December 2026. Prepared by the project for review by the Mozilla Foundation, the
district education office and each school's advisory council. It follows the structure of a
GDPR Article 35 DPIA (the form Mozilla and most funders recognise), applied to Pakistani law
and to the school's own decisions. It is not legal advice; section 9 lists what a lawyer must
confirm.

## 1. Why a DPIA

The pilot processes information about **children**, in a **conflict-affected area**, including
**voice recordings** and **school performance**, and uses **new technology** (on-device AI).
Any one of these would call for an assessment.

## 2. What the processing is

**Purpose.** Help Grade 5-6 pupils who are behind in reading Pashto: the right stories and
practice for each child, quick reading checks for teachers, and an evaluation of whether it
works.

**Nature.** One Mac mini per school serves a local website over the school's own Wi-Fi to
about eight shared tablets. Nothing goes to the internet or a cloud service. Code is open
source (Apache 2.0).

**Data subjects.** About [N] pupils aged roughly 10-13 across three schools; their guardians;
teachers; elders who record stories; pupils who help record elders.

**Data.** See [THREAT_MODEL.md](THREAT_MODEL.md), "What we protect". In summary:

| Category | Items | Special or sensitive? |
| --- | --- | --- |
| Identity | pupil display name, class, grade, sex | Children's data; sex is sensitive locally (girls' schooling) |
| Education | reading-check results, error positions, practice answers, reading events | School records |
| Voice | pupils' reading recordings (consent only, deleted at once); elders' recordings | Biometric-capable; voice of children |
| Consent | guardian name, method, witness, date, form version | |
| Staff | teacher name, role, PIN hash | |
| Not collected | photos, dates of birth, addresses, phone numbers, ethnicity, religion, location tracking, device identifiers, analytics | |

**Flows.**

1. Tablet ↔ hub on the school Wi-Fi (HTTPS where set up).
2. Hub → encrypted USB backups held by the school's operators.
3. Hub → district hub by USB: signed class totals only, groups under five suppressed.
4. Hub → evaluation assessors: results under pseudonymous codes, only for pupils whose guardian
   agreed to research.
5. Nothing to the project team, Mozilla or any other party.

**Retention.** Proposed periods in [RETENTION.md](../operations/RETENTION.md), confirmed by each
school; the clean-up only reports until the school switches it on.

## 3. Consultation

To be done before the pilot, and recorded here:

- [ ] Head teachers and teachers of the three schools.
- [ ] Each village advisory council (includes mothers' representation, through women teachers
      or lady health workers where men cannot meet mothers directly).
- [ ] Guardians, at a parents' meeting, with the Pashto privacy notice read aloud.
- [ ] District education office.
- [ ] Pupils, in an age-appropriate session: what the tablet keeps and who sees it.
- [ ] Mozilla Foundation's privacy reviewers.

## 4. Necessity and proportionality

| Principle | How the design meets it |
| --- | --- |
| Lawful basis | The school's public task of education for class lists and results; guardian consent, per purpose, for recordings, elder stories and research (Pakistani law: see section 9). |
| Purpose limitation | Data is used for teaching and the agreed evaluation only. No advertising, no sale, no model training on children's data, written into the README and the privacy notice. |
| Data minimisation | No passwords, emails, photos, dates of birth or contact details for pupils. Reading audio deleted at the end of a check. District sees totals only. |
| Accuracy | Teachers correct names and results; scoring rules are fixed, versioned and stored with each result; corrections add a new result rather than overwrite. |
| Storage limitation | Nightly clean-up with school-agreed periods; deletion list replayed after a restore so deleted data does not return. |
| Security | See section 6 and [AUDIT.md](AUDIT.md). |
| Rights | Guardians can see, correct and withdraw through the head teacher; consent is per purpose and recorded with its history. |
| Fairness | Code, not AI, scores; AI never labels or ranks a child; AI drafts need two teachers. |
| No transfer abroad | Data stays in the school; the project team cannot reach it. |

## 5. Risks to children and families

Likelihood and severity: Low / Medium / High, before and after measures.

| # | Risk | Before | Measures | After |
| --- | --- | --- | --- | --- |
| R1 | Hub stolen, records of named children (incl. girls' attendance) read | Medium / High | Lockable cabinet; disk encryption by the school's choice (default on); health page flags unencrypted hubs; incident procedure | Low / High with encryption; Medium / High without |
| R2 | Backup stick lost | Medium / High | Encrypted, authenticated backups; recovery code held apart by the district | Low / Low |
| R3 | A child's results seen by other pupils or villagers on a shared tablet | Medium / Medium | No results on pupil pages; teacher idle sign-out; no-store caching; per-pupil offline pages cleared on sign-out | Low / Medium |
| R4 | A pupil guesses a teacher PIN and changes results or consent | Medium / Medium | Doubling lock-outs, device throttle, PIN reset ends sessions | Low / Medium |
| R5 | Results used to label, shame or track a child | Medium / High | Bands are for teachers only; no rankings; AI never scores; district sees totals | Low / Medium |
| R6 | A child's voice kept or shared | Low / High | Consent per purpose; deleted at end of check; 30-day safety net; out of backups; never published | Low / Medium |
| R7 | Pressure from local power holders to hand over lists (e.g. which girls attend) | Low / High | No export of named lists beyond the school CSV for teachers; district totals suppress small groups; incident procedure involves district and advisory council; sex field under review | Low / High (residual, organisational) |
| R8 | Elder recordings published against the speaker's or village's wishes | Low / Medium | Speaker agreement and council date required; withdrawal deletes | Low / Low |
| R9 | Evaluation data re-identified | Low / Medium | Pseudonymous codes linkable only on the hub; research consent required; medians blank for n<5 | Low / Low |
| R10 | Software flaw exposes data | Medium / Medium | Code review, tests, dependency and static scanning in CI, signed updates, outside review before pilot | Low / Medium |
| R11 | AI produces harmful content for children | Medium / Medium | Off by default; release test per model; teacher approval by two teachers | Low / Low |
| R12 | Insider (teacher) browses or copies records | Low / Medium | Role limits (see AUDIT.md A9), training, signed undertaking; access log is a follow-up | Low / Medium |

## 6. Measures in place

- Offline by design; no cloud; no telemetry.
- Consent per purpose, append-only history, "no record means no".
- Disk encryption (school's choice) and encrypted backups.
- Teacher PIN lock-out and throttle, idle sign-out, session end on PIN change, HTTPS with the
  hub's own certificate authority, CSRF and header protections.
- Signed updates; signed, suppressed district totals.
- Retention clean-up and deletion ledger.
- Incident response with same-day reporting ([INCIDENT_RESPONSE.md](../operations/INCIDENT_RESPONSE.md)).
- Continuous security checks in CI.

## 7. Measures still to take before the pilot

1. Translate and test the privacy notice and consent forms in Pashto; train teachers to explain
   them aloud.
2. Decide finding A9 (who may see reading results).
3. Decide whether `sex` is recorded per pupil or only as class totals entered by the teacher.
4. Agree retention periods with each school and switch the clean-up on.
5. An outside security review of a hub as installed.
6. Teacher and operator confidentiality undertaking.
7. An access log of teacher views of pupil records.
8. Legal review (section 9).

## 8. Sign-off

| Role | Name | Decision | Date |
| --- | --- | --- | --- |
| Project lead | Muhammad Atif Iqbal | | |
| Head teacher, school 1-3 | | | |
| District education office | | | |
| Advisory council, village 1-3 | | | |
| Mozilla Foundation reviewer | | | |

Review: before the pilot starts, at midline, and whenever a feature adds new data or a new flow.

## 9. Law to confirm

Checked from secondary sources on 16 December 2026, to be confirmed by a Pakistani lawyer:

- Pakistan has no comprehensive data protection act in force; the Personal Data Protection
  Bill has been drafted several times but not enacted. The Prevention of Electronic Crimes Act
  2016 (amended 2025) covers unauthorised access to and disclosure of data.
- Any Khyber Pakhtunkhwa education department rules on pupil records and research in schools.
- Rules for research with children (ethics approval for the evaluation).
- The project follows GDPR-level practice regardless, because Mozilla expects it and it is the
  higher bar.
