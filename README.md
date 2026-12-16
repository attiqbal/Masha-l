# Masha'l (مشعل)

**Community-owned, offline Pashto reading for village schools, with AI only where it has earned its place.**

Masha'l ("torch" in Pashto) is a small server that a village school owns and runs itself. It sits in the school, needs no internet and no cloud account, and serves a Pashto library, reading practice and teacher tools to shared tablets over the school's own Wi-Fi. Teachers stay in charge of everything children see.

> **Status: early working prototype.** The hub software in this repository runs end to end on a laptop (try the demo below). It has not yet been used in a school, and the sample Pashto texts still need checking by a native speaker and a teacher. Year one (June 2027 to May 2028) pilots it in Khyber, subject to funding through the Mozilla Foundation Fellowship. No partner has been contacted yet.

**For reviewers, in 30 seconds**

- **What:** an offline school server that gives Grade 5-6 pupils in Khyber Pashto reading practice on shared tablets, with teachers approving everything children see.
- **What exists today:** working hub software with tests, documentation and a clickable demo ([walkthrough](#see-it-in-30-seconds), [what's built](#whats-built)).
- **Who has a say:** teachers approve all content; a Pashto language panel, education NGOs and village advisory councils review content and AI quality, and can stop an AI feature going live ([governance](docs/GOVERNANCE.md)).
- **How it keeps running:** two local operators per school, a monthly maintenance round by a local IT team, signed updates by USB, a spare hub ([maintenance](docs/MAINTENANCE.md)).
- **How we will know it works:** baseline, mid-point and endline reading checks in pilot and comparison schools, with a target gain set in advance ([evaluation](docs/EVALUATION.md)).
- **Plan and costs:** [year-one plan](docs/PLAN.md), [cost per pupil](docs/COST.md).

<p align="center">
  <img src="docs/screenshots/05-library.png" width="32%" alt="Pupil library, right to left">
  <img src="docs/screenshots/08-reading-check.png" width="32%" alt="Teacher marking a one-minute reading check">
  <img src="docs/screenshots/03-review.png" width="32%" alt="Teacher approving a story">
</p>

## See it in 30 seconds

<p align="center"><img src="docs/screenshots/walkthrough.gif" width="420" alt="Walkthrough: tablet, pupil library, Pashto reader, teacher home, story approval, reading check, class progress, guardian consent"></p>

All names and results are invented demo data. The sample Pashto still needs a native speaker's check.

## Try it

```
uv sync
uv run mashal demo     # builds an invented demo school and opens it at http://localhost:8000
```

Every teacher's PIN is **1234**. The ten-minute walkthrough is in [docs/DEMO.md](docs/DEMO.md). A static click-through copy of the same demo can be published to GitHub Pages ([how](#demo-site)).

## The problem

Children in Pakistan's merged districts are left out of AI twice. Cloud tools stop when the signal does, and open speech models handle Pashto poorly. Many children reach Grade 5 still unable to read a simple story in their own language.

## What Masha'l does

- **One hub per school.** A Mac mini serves a local website to shared reading devices over the school's Wi-Fi. Lessons never need the internet; updates arrive signed, by USB.
- **Pashto reading first.** Year one is for Grade 5-6 pupils in Khyber who are behind in reading Pashto, with money stories for early financial literacy.
- **Teachers decide.** Nothing reaches a child until a teacher approves it; a teacher never approves their own writing, and an AI draft needs two teachers. The database itself refuses anything else.
- **Code, not AI, scores reading.** The one-minute reading check is marked by the teacher and scored by fixed, versioned rules. AI never marks, ranks or labels a child.
- **AI only when it has earned it.** Every AI feature is off until it passes a published test on the hub's own hardware. With AI off, everything still works.
- **The village owns its data.** Pupil records never leave the school; the district only receives anonymised class totals. Children's recordings are never published or used to train a model. Elders' stories belong to the village.

## What's built

| Area | What works today | Docs |
| --- | --- | --- |
| Pupil library | Right-to-left Pashto reader with read-along when a recording exists, letters chart, offline practice, elders' stories (with consent) | [library](mashal/library/README.md) |
| Reading check | One-minute oral reading check, teacher taps errors, fixed scoring, progress by pupil and class, term reports, baseline/endline view | [reading check](mashal/reading_check/README.md) |
| Teachers and school | PIN sign-in, shared tablets opened per class, pupils tap their name (no passwords), class lists, guardian consent, approval workflow | [architecture](docs/ARCHITECTURE.md) |
| Hub care | USB backup and restore tests, signed offline updates with rollback, health page, data retention, local HTTPS, district sync by USB | [operations](docs/operations/) |
| Local AI | Off by default; drafts practice for teachers to approve; release gates and a circuit breaker | [AI](docs/AI.md) |
| Tablets | Installable web app on the hub, Android kiosk app that finds the hub and stays locked to it, e-paper mode (not yet tried on a real tablet) | [tablet](docs/TABLET.md) |
| Subjects | Subject tiles on the pupil home page, lessons and fixed-rule quizzes for any subject, content packs through teacher approval | [subjects](docs/SUBJECTS.md) |
| Open content | Kolibri-compatible export and import | [Kolibri](docs/KOLIBRI.md) |

## How it fits together

```mermaid
flowchart LR
  subgraph School["School (no internet needed)"]
    T1[Shared tablets<br/>pupils tap their name] -- school Wi-Fi --> HUB
    T2[Teacher phone or laptop<br/>PIN sign-in] -- school Wi-Fi --> HUB
    subgraph HUB["Masha'l hub (Mac mini)"]
      direction TB
      CORE[core<br/>schools, sign-in, consent,<br/>teacher approval]
      LIB[library<br/>reader, practice, elders' stories]
      RC[reading_check<br/>fixed scoring, reports]
      OPS[ops<br/>backup, updates, health, HTTPS]
      AI[ai<br/>local models, off by default]
      DB[(one SQLite file)]
      LIB --> CORE
      RC --> CORE
      AI -- drafts only --> CORE
      CORE --> DB
      LIB --> DB
      RC --> DB
      OPS --> DB
    end
  end
  USB[[USB stick]] -- signed updates, approved content --> OPS
  OPS -- backups; anonymised class totals --> USB
  USB --> DIST[District hub<br/>signs updates, collects totals]
```

Python and FastAPI, server-rendered pages, one SQLite file, no Docker and no database server, so a backup is one file and one local operator can look after it. More in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/DESIGN.md](docs/DESIGN.md).

## Repository map

| Path | What it is |
| --- | --- |
| [mashal/](mashal/) | The hub: `core`, `library`, `reading_check`, `ops`, `ai`, `security`, `tablet`, `subjects`, shared `web` templates |
| [tests/](tests/) | Unit and page tests (`uv run pytest`) |
| [tests_e2e/](tests_e2e/) | Browser tests of the demo walkthrough (Playwright) |
| [docs/PLAN.md](docs/PLAN.md) | Year-one plan: goals, milestones, budget, evaluation, risks |
| [docs/GOVERNANCE.md](docs/GOVERNANCE.md) | Who reviews content, Pashto and AI models, and who can say no |
| [docs/MAINTENANCE.md](docs/MAINTENANCE.md) | Monthly maintenance cycle, troubleshooting, and how hubs keep running after the fellowship |
| [docs/EVALUATION.md](docs/EVALUATION.md) | How reading gains are measured: rounds, target gain, analysis, ethics |
| [docs/DESIGN.md](docs/DESIGN.md) | Product design: users, screens, rules, AI release tests |
| [docs/UI.md](docs/UI.md) | Look and feel: design tokens, components, right-to-left, touch and e-paper rules |
| [docs/COST.md](docs/COST.md) | Cost per pupil: school hub versus cloud AI |
| [docs/security/](docs/security/THREAT_MODEL.md) | Threat model, security audit, privacy notice for families, data protection impact assessment |
| [docs/teachers/](docs/teachers/) | Teacher materials: reading catch-up scope and sequence, co-design workshop kit, quick start, content style guide |
| [docs/context/](docs/context/) | Khyber regional context: region profile, Pashto dialect and spelling guide, cultural design guide, stakeholders, recommendations, sources |
| [docs/DEMO.md](docs/DEMO.md) | Ten-minute demo walkthrough |
| [tablet/](tablet/README.md) | Android kiosk app for pupils' tablets, and screen testing notes ([docs/TABLET.md](docs/TABLET.md)) |
| [mockup/index.html](mockup/index.html) | The original clickable design mockup |

## Demo site

`uv run mashal demo --static site --base /Masha-l/` writes a static copy of the demo hub: every page of the invented school, with saving switched off. The `Demo site` workflow builds it on every change. To publish it at `https://<owner>.github.io/Masha-l/`, the repository owner sets **Settings → Pages → Source: GitHub Actions** and adds a repository variable `DEMO_SITE` = `on`.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Pashto speakers and teachers checking texts are the most valuable help right now.

## Licences

Code: Apache License 2.0 ([LICENSE](LICENSE)). Documents and content: CC BY 4.0. The bundled Noto Naskh Arabic font is under the SIL Open Font Licence. Final licences will be agreed with the Mozilla Foundation if the project is funded.

## Contact

Muhammad Atif Iqbal, project lead: [github.com/attiqbal](https://github.com/attiqbal).
Questions, Pashto corrections and offers to help are welcome as [issues](https://github.com/attiqbal/Masha-l/issues).
