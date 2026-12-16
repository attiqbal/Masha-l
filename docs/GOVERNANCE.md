# Governance: who reviews Masha'l, and who can say no

Masha'l is meant to belong to the schools and villages that use it. This page sets out who
checks the Pashto, the content, the AI models and the reading-check rules, how often, and what
each group can stop.

> **Status, December 2026: a plan, not an agreement.** No partner named on this page has been
> contacted yet. The University of Peshawar's Pashto department, education NGOs and the
> district office are **planned review partners**, to be approached in February and March 2027
> after shortlisting. They will be named as partners only once they agree. Until then, every
> Pashto text in this repository is marked "not yet checked".

## The groups and what they decide

| Group | Who | Reviews | Can stop | Status |
| --- | --- | --- | --- | --- |
| **Teachers** | Grade 5-6 Pashto teachers in each pilot school, including women teachers | Every story, passage, practice set and lesson before a pupil sees it | Anything reaching their pupils: nothing is published without a teacher's approval, and AI drafts need two different teachers | Built into the hub today (approval workflow) |
| **Teacher co-design group** | Nine teachers, three per pilot school | The reading levels, the daily session plan, the reading-check procedure and bands, the curriculum mapping | Changes to how reading is taught or checked | Planned for Jun-Aug 2027 ([workshop kit](teachers/CODESIGN_WORKSHOP.md)) |
| **Village advisory council** | Elders, a religious scholar, women and parents from each village | Whether content fits local values; elders' recordings and who may hear them; the privacy notice for families | Elders' recordings leaving the village; content they find unsuitable is sent back to teachers for review | Planned for Q1 2027-28. It cannot restrict a child's access to reading or see any child's records |
| **Pashto language panel** | Planned: the University of Peshawar Pashto department (and the Pashto Academy for spelling), plus native-speaker reviewers from Khyber | Spelling and grammar of all Pashto text; the house spelling (Peshawar or Afghan endings); the AI test sets; whether a model's Pashto is good enough | Any AI feature going live: its release test needs the panel's sign-off on the test set and the result | Planned partner, to be approached Feb-Mar 2027 |
| **Education NGO partners** | Planned: one lead local NGO with a field coordinator, and other education NGOs working in the merged districts | Teaching fit, child safeguarding, the evaluation design, whether the hub is run as intended in each school | A school's go-live if safeguarding or consent is not in place | Planned partners, to be approached Feb-Mar 2027 |
| **District steering group** | District Education Office, Khyber; a head teacher from each pilot school; the lead NGO; the project lead | Quarterly results, incidents, the update schedule, the district rollout plan | Releases to schools; a school joining or leaving the pilot | Planned; meets quarterly |
| **Project lead and maintainers** | Muhammad Atif Iqbal, and later a second maintainer from a local partner | Code, tests, security, releases | Code that breaks the [rules the code keeps](../CONTRIBUTING.md#rules-the-code-keeps) | Today |

The rule underneath all of this: **people decide, code enforces, AI only drafts.** The hub's
database refuses content that no teacher approved, and AI features stay off until the people
above say they have passed.

## What is reviewed, and how often

### Content (monthly)

- Teachers approve each item in the hub before pupils see it. A teacher never approves their own
  writing.
- Once a month the language panel reviews a batch: everything published or changed that month,
  as listed on the hub's Pashto checks page (`/library/teacher/language`), on screen or printed.
  Each item is marked **reviewed** or **needs fix**. A story marked needs fix is hidden from pupils at once and
  goes back to the teacher who wrote it.
- New knowledge packs (health, money, local history) also go to the subject's own reviewer
  before publication: for example the district Lady Health Worker coordinator for health, and
  the imam for the money stories' stance on interest ([stakeholders](context/STAKEHOLDERS.md)).

### AI models (before any switch-on, and after every model change)

1. The developer runs the offline test harness (`python -m mashal.ai eval`) on a fixed test set
   whose name and checksum are recorded in every report ([AI.md](AI.md)).
2. The language panel checks the test set itself first. The current set (`pashto-v1`) was written
   by the developer and is not quoted outside the project until it has been checked.
3. Teachers rate real drafts on the hub. The published threshold for practice drafting: at least
   100 drafts rated, at least 70% usable after light edits.
4. The panel and the teachers' representatives sign off the result. Only then is the gate
   recorded on that hub, for that exact model. A new model starts again at step 1.
5. Every result is published, failures included.

AI never scores, ranks or labels a child. That is a fixed rule, tested on every change, and not
something any group above can vote to change.

### Reading-check and levelling rules (once a term)

The scoring rules (`orf-1`), passage levels (`level-1`) and comprehension marking (`comp-1`) are
fixed, versioned code. The co-design group checks the levels against the teachers' own ordering
of real passages and the bands against what they see in class. A change makes a new rule version;
old results keep the version they were scored with, so nothing is rescored silently. During the
pilot's evaluation, rules are frozen from baseline to endline ([EVALUATION.md](EVALUATION.md)).

### Data and privacy (each term, and after any incident)

The steering group reviews the district summary files, which hold only class totals with small
counts hidden ([district sync](operations/DISTRICT_SYNC.md)), and every incident report
([incident response](operations/INCIDENT_RESPONSE.md)). The advisory council is told when an
incident happens; it never sees records.

## How decisions are recorded

- Each review round produces a short dated note: what was reviewed, by whom (with their
  consent to be named), what was decided, and what was sent back. Notes are kept in the
  repository under `docs/reviews/` from the first round on, with no pupil data in them.
- Disagreements are written down, not smoothed over.
- Content changes are traceable in the hub itself: every version records who wrote it and who
  approved it.

## Paying people for their time

Reviewers are paid, not asked to volunteer. The year-one budget has $1,000 for university review
(design, ethics, language), $2,250 for the nine co-design teachers and $300 for advisory council
and parent sessions ([PLAN.md](PLAN.md#budget-us25000-project-budget)). Reviewers who write or
correct content are credited under CC BY, or left uncredited if they prefer.

## After the fellowship

The review groups are meant to outlast the funding. The aim for May 2028 is that teachers,
the language panel and the district steering group run the monthly and termly reviews without
the developer, with the cost carried in the district rollout plan ([MAINTENANCE.md](MAINTENANCE.md#after-the-fellowship)).
Whether partners can take this on is one of the questions for the February-March 2027
conversations.
