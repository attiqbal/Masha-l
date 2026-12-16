# Evaluation: how we will know whether Masha'l helps children read

This page sets out how the year-one pilot measures change in Pashto reading: what is measured,
when, by whom, what gain we are aiming for, and how the results will be reported. It builds on
the baseline, mid-point and endline rounds that are already built into the hub's reading check
([reading check](../mashal/reading_check/README.md#term-reports-and-evaluation)).

> **Status, December 2026: a draft plan.** The targets below are planning figures, not results.
> The design will be checked with the evaluation and university partners (planned, to be
> approached in February and March 2027), approved by an ethics committee in Q1 of the pilot,
> and published in final form before baseline testing starts.

## The question

Do Grade 5-6 pupils who are behind in Pashto reading, and who use Masha'l in daily reading
sessions for about six months, read more fluently and with better understanding than
similar pupils in comparison schools?

This is an **exploratory pilot**, not a definitive trial. With three schools in each group it can
show whether the change is large and consistent enough to justify a bigger study and a district
rollout. It cannot prove an effect on its own, and we will say so in the results.

## Who takes part

| Group | Schools | Classes | Pupils (about) |
| --- | ---: | ---: | ---: |
| Pilot: hub, tablets, daily 30-minute reading sessions | 3 | 6 | 180 |
| Comparison: usual teaching, same tests | 3 | 6 | 180 |

All pupils in the twelve Grade 5-6 classes are tested, with guardian consent and the child's own
agreement on the day. Comparison schools are matched to pilot schools on district area, girls' or
boys' school, and size. They receive their own results, and hardware for them is costed in the
district rollout plan ([PLAN.md](PLAN.md)).

## The three rounds

| Round | Window | Purpose |
| --- | --- | --- |
| **Baseline** | September to November 2027 (tests in September, before daily sessions start) | Starting point for every pupil in both groups |
| **Mid-point** | December 2027 to February 2028 | Course correction: are sessions happening, are levels right? Not used to judge the pilot |
| **Endline** | March to May 2028 (tests in March, about six months after baseline) | Change since baseline |

These windows are the ones the hub's reading-check setup page adds with one button. A pupil's
latest check in a round counts for that round.

## What is measured

| Measure | Instrument | Scored by |
| --- | --- | --- |
| **Main: reading fluency**, words correct per minute (WCPM) on a grade-level passage | One-minute oral reading check in the hub | Fixed rules `orf-1` |
| Reading band: independent (95% accuracy or more), instructional (90% to under 95%), frustration (under 90%) | Same check | Fixed rules `orf-1` |
| Comprehension: share of questions answered correctly after reading | Questions stored with each passage | Teacher (open questions) and fixed rules `comp-1` |
| Girls and boys | The same measures, reported separately | |

Rules for fair measurement:

- **Independent assessors**, not the pupils' own teachers, run the baseline and endline checks
  in both groups. They use the hub's assessor export, which identifies pupils only by
  pseudonymous codes, never names.
- **Equivalent passages.** Two passages of the same level per grade, checked by the co-design
  teachers and the language panel. Forms are rotated so half of pupils read form A at baseline
  and form B at endline, and half the reverse.
- **Scoring rules are frozen** from baseline to endline. Each result records the rule version it
  was scored with.
- **Double scoring.** One check in ten is marked by a second assessor at the same time. We aim
  for both to land within 3 WCPM of each other; where they do not, assessors are retrained before
  the round continues.
- **No recordings.** The evaluation needs no audio. Recording stays switched off unless a
  guardian has agreed, and audio is deleted at once.

## The target gain

**Main target:** between baseline and endline, pilot pupils' reading fluency rises by **at least
10 words correct per minute more** than comparison pupils', on average.

**Secondary targets:**

- The share of pilot pupils in the frustration band falls by **at least 15 percentage points**
  more than in comparison schools.
- Comprehension scores rise more in pilot schools than in comparison schools.
- **Girls gain as much as boys** in the pilot schools, and get equal minutes on the reading
  devices.
- At least **80% of pupils** tested at baseline are also tested at endline, in both groups.

Why 10 WCPM: it is a change a teacher would notice in class, large enough to be seen with this
number of pupils, and modest for six months of daily practice among pupils who start well
behind. It is a planning figure. After baseline, once real starting scores are known, the
evaluation partner may adjust it, and any change is published before endline with the reason.

## Is the pilot running as planned?

An effect, or the lack of one, means little if sessions did not happen. Alongside the reading
measures we track:

| Measure | Target | Source |
| --- | --- | --- |
| Reading sessions held | 4 or more a week per class | Teacher log; device minutes in the district summary |
| Device minutes per pupil | At least 60 a week, equal for girls and boys | District summary file (class totals only) |
| Pupils' practice | Practice answers and share correct per class | District summary file |
| Teachers working without the developer | Teachers run checks and approve content on their own by Q2 | Field coordinator's observation |
| Hub up for lessons | 95% of school days | [MAINTENANCE.md](MAINTENANCE.md) |

The district summary file holds class totals only, with counts under five hidden
([district sync](operations/DISTRICT_SYNC.md)), so none of this tracks a single child.

## Analysis

- The main estimate is the difference in WCPM gain between pilot and comparison pupils,
  adjusted for baseline score, grade and girls' or boys' school, with schools treated as
  clusters. With so few schools, we report the estimate with its uncertainty and a
  school-by-school table, rather than a single pass or fail.
- A planned look at pupils who started in the frustration band, since they are the pilot's
  main audience.
- The analysis plan is published in this repository before baseline testing, and the results
  are published at the end of the pilot whatever they show, failures and missed targets included.
- The hub's own evaluation page is descriptive (medians and changes per class). The comparison
  with control schools is done outside the hub, from the assessors' pseudonymous export.

## Ethics and privacy

- Ethics approval and site agreements in Q1 (June to August 2027), before any testing.
- Written guardian consent, and the child's own agreement on the day. A child who does not want
  to read is not tested.
- No pupil's name or result leaves the school. Assessors work with codes; the district and the
  public see class totals only.
- Results are never used to rank teachers or schools.

## Who does what

| Task | Who |
| --- | --- |
| Final design, analysis plan and ethics review | Planned university partner, with the project lead |
| Assessor recruitment and training, data collection | Planned lead NGO and field coordinator; independent assessors |
| Passage forms and level check | Teacher co-design group and the Pashto language panel |
| Analysis and write-up | Project lead with the university partner; reviewed by the steering group |

Budget: $1,600 for independent assessors (about 360 pupils, tested twice) and $1,000 for
university review, which covers design, ethics and language ([PLAN.md](PLAN.md#budget-us25000-project-budget)).
