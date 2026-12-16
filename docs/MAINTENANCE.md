# Maintenance: keeping school hubs running

Masha'l is public infrastructure for a school, so it has to keep working after the developer
leaves the room. This page sets out who looks after the hubs, the monthly cycle of checks and
updates for software and hardware, how problems are fixed, and how it carries on after the
fellowship.

> **Status, December 2026: a plan.** The tools it relies on (health page, USB backups and
> restore tests, signed offline updates, rollback) are built and tested in this repository. The
> people are not yet in place: operators are recruited and trained in 2027, and the local IT
> partner is a **planned partner**, to be approached in February and March 2027. No partner
> has been contacted yet.

## Who does what

| Role | Who | Time | Does |
| --- | --- | --- | --- |
| **School operators** | Two per school, from the village (for example a teacher and a school clerk or a young graduate) | About an hour a week | Morning health check, Friday USB backup, monthly restore test, first-line fixes, installing updates from a stick |
| **Head teacher** | Each pilot school | A few minutes a week | Resets teacher PINs, signs off updates, keeps the backup sticks, calls the district hub when something is wrong |
| **Local IT team** | Planned: a local IT partner or technician based in the district, working with the district hub | One visit per school a month, plus call-outs | Runs the district hub, tests and signs updates, carries update sticks on the monthly round, repairs and swaps hardware, trains new operators |
| **Field coordinator** | Planned: part-time, from the lead NGO | Monthly | Joins the monthly round, collects issues from teachers, keeps the issue log |
| **Developer and maintainers** | Project lead now; a second maintainer from the local IT partner by the end of year one | Ongoing | Fixes bugs, builds releases, writes up incidents, keeps these documents current |

The budget pays the operators about $20 a month each ($1,440 for the year) and the field
coordinator about $350 a month ([PLAN.md](PLAN.md#budget-us25000-project-budget)). The local IT
team's monthly visits are planned to share the coordinator's travel line; the exact
arrangement is agreed with the partner.

## The cycle

### Every day and every week (school operators)

| When | Task | How |
| --- | --- | --- |
| Every morning | Check the health page: every line should say OK | `http://<hub>:8000/ops/health` |
| Every Friday | USB backup, swap the two sticks, keep one away from the hub | `sudo mashal-ops backup` |
| Every night (automatic) | Local backup, restore test of that copy, data clean-up | Runs at 02:30 by itself |

Details: [operator's guide](operations/OPERATOR_GUIDE.md).

### Every month (operators and the local IT team, on one visit)

A visit of about two hours per school, with a fixed checklist. The result goes in the issue log.

**Software**

1. Install the month's signed update, if there is one: `sudo mashal-ops update install /Volumes/<stick>/mashal-update-<version>.mup`
   from the stick the local IT team brings ([updates](operations/UPDATES.md)). Updates are tested on
   the district hub first, which doubles as the spare.
2. Run the restore test on this week's USB stick: `sudo mashal-ops restore-test --from /Volumes/<stick>`.
3. Read the health page's history: missed backups, rollbacks, clock drift, disk space, AI pauses.
4. Export the termly district summary file when due ([district sync](operations/DISTRICT_SYNC.md)).
5. Check the language panel's monthly batch has been applied: items marked "needs fix" are
   hidden and back with their teacher ([GOVERNANCE.md](GOVERNANCE.md)).

**Hardware**

1. Hub: cabinet locked, air holes clear of dust, cables tidy, the hub restarts on its own after
   the power is pulled for a minute.
2. UPS: the battery still carries the hub, router and access point through a short power cut
   (time it).
3. Tablets: each one charges, opens the hub, has room left; screens and cases intact. Check
   the kiosk app still locks to the hub ([tablet](TABLET.md)).
4. Headsets: microphone and both ear pieces work; swap broken ones from the spares.
5. Wi-Fi: signal in every classroom that uses the tablets.

**People**

1. Ask teachers what is not working, in their words. Write it down.
2. If an operator has left, train the replacement on the spot (the operator's guide is one page
   per task).

### Every term (district steering group)

Review the issue log, uptime and backup record for each school, incidents, and which updates
went out. Decide the next term's release plan.

### Every year

Replace UPS batteries as needed, review this page and the [incident response](operations/INCIDENT_RESPONSE.md)
plan, renew the hub HTTPS certificates if used, and run a full rebuild drill: install a hub from
the kit and restore the latest backup onto it.

## Troubleshooting

| Problem | First step (operator) | If that fails |
| --- | --- | --- |
| Tablets cannot open the hub | Is the hub on? Is the router's light on? Restart the router, then the hub | Call the local IT team |
| Health page says **Act now** | Read the one-line advice on the page and follow it | Call the local IT team the same day |
| Backup failed | Try the other stick; check it has space | Local IT team replaces the stick |
| Restore test failed | Take a fresh USB backup, then run the test again | Local IT team, same week |
| An update went wrong | `sudo mashal-ops update rollback` | Local IT team; developer writes up the cause |
| Hub will not start | Check power and the UPS | Local IT team swaps in the spare hub and restores the latest backup |
| Hub lost or stolen | [Incident response](operations/INCIDENT_RESPONSE.md), level 1: tell the head teacher and the district hub the same day | Spare hub installed from the kit; PINs reset |
| A tablet or headset breaks | Use a spare | Local IT team repairs or replaces on the next round |
| Wrong or harmful content published | The teacher retires it in the hub at once | Incident response, level 2 |

The aim is that most problems are fixed locally the same day, and the developer is needed only
for bugs.

## Spares and repairs

- The district hub is the spare hub. With the backup stick, a school can be back on a working
  hub the same day.
- Spare tablet, USB sticks and two headsets per school are in the hardware plan
  ([bill of materials](hardware/BILL_OF_MATERIALS.md)).
- Hardware is bought locally where possible, so repairs and replacements are local too.
  Nothing in Masha'l needs a Mac: the same software installs on a Linux mini-PC if prices or
  supply change.

## What we track

| Measure | Target | Source |
| --- | --- | --- |
| School days the hub was up for lessons | 95% or more | Health page history, issue log |
| Weeks with a USB backup taken | 90% or more | Health page |
| Monthly restore tests passed | Every month | Health page, visit checklist |
| Faults fixed locally without the developer | 80% or more | Issue log |
| Operators in every school who have passed a restore drill | 2 of 2 | Training record |

These are year-one targets, reported each term to the steering group and published at the end
of the pilot, misses included.

## After the fellowship

The design keeps running costs low and skills local, so a school does not depend on the project
to keep going:

- **The school owns the hub.** Hardware, data and the backup sticks stay with the school. Nothing
  needs a cloud account, a subscription or a licence fee.
- **Costs are small and known.** About $8 per pupil a year for the hub over four years, plus
  operators and devices ([COST.md](COST.md)). The district rollout plan, delivered in May 2028,
  costs a district-run version with real pilot numbers.
- **Skills stay local.** Operators and the local IT team are trained during the pilot. The
  handover guide (Q4) is written for them, not for developers.
- **The code stays open.** Apache 2.0 code and CC BY content, with documentation for each task,
  so any local technician or university can pick it up.
- **More than one maintainer.** By May 2028, a second maintainer from the local IT partner or a
  university can build and sign releases.

Who pays for operators and the local IT team after May 2028 is not settled. Options to explore
with the district office and partners in 2027 include the district education budget, the lead
NGO's programmes and the provincial digital education programme. This is an open risk, and the
pilot's job is to give them real costs to decide with.
