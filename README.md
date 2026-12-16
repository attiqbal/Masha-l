# Masha'l (مشعل)

**Community-owned, offline Pashto AI for village schools.**

Masha'l ("torch" in Pashto) is a small AI server that a village owns and runs itself. It sits in the school, needs no internet and no cloud account, and runs open Pashto language and speech models. Teachers stay in charge of everything children see.

> **Status: proposal.** Masha'l is a new open-source project. Nothing is built yet beyond the clickable mockup in this repository. Year one (June 2027 to May 2028) builds it, subject to funding through the Mozilla Foundation Fellowship.

## The problem

Children in Pakistan's merged districts are left out of AI twice. Cloud tools stop when the signal does, and open speech models handle Pashto poorly. Many children reach Grade 5 still unable to read a simple story in their own language.

## What Masha'l does

- **One hub per school.** A Mac mini serves a local website to eight shared reading devices over the school's own Wi-Fi. Lessons never need the internet; updates arrive signed, by USB.
- **Pashto reading first.** Year one helps Grade 5-6 pupils in Khyber who are behind in reading Pashto, with money stories for early financial literacy.
- **Teachers decide.** Nothing reaches a child until teachers approve it. Code, not AI, scores every reading check. AI never marks or ranks a child.
- **AI only when it has earned it.** Each AI feature stays switched off until it passes a published test on the hub's own hardware. If AI fails, everything still works.
- **The village owns its data.** Pupil records never leave the school. Children's recordings are never published or used to train a model. Elders' stories belong to the village.
- **After school, for adults.** Seven expert-approved Pashto knowledge packs (water, climate, waste, biogas, culture, small trade, money basics) as text and audio.

## What's here

| Path | What it is |
| --- | --- |
| [docs/PLAN.md](docs/PLAN.md) | Year-one plan: goals, milestones, budget, evaluation, risks |
| [docs/DESIGN.md](docs/DESIGN.md) | Product design: users, screens, rules, AI release tests, architecture |
| [docs/teachers/](docs/teachers/) | Teacher materials: reading catch-up scope and sequence, co-design workshop kit, quick start, content style guide |
| [mockup/index.html](mockup/index.html) | Clickable mockup of the teacher and pupil screens (open in a browser) |

## Licences

Code: Apache License 2.0 ([LICENSE](LICENSE)). Documents and content: CC BY 4.0. Final licences will be agreed with the Mozilla Foundation if the project is funded.

## Contact

Muhammad Atif Iqbal. [Add a contact link.]

## Try it

```
uv sync
uv run mashal demo     # builds a demo school hub and opens it at http://localhost:8000
```

Teachers' PIN is 1234. The ten-minute walkthrough is in [docs/DEMO.md](docs/DEMO.md).

## Running the hub (development)

```
uv run mashal serve    # then open http://localhost:8000
uv run pytest
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the code layout.
