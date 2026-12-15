# Masha'l demo walkthrough

A ten-minute tour of one school hub, for funders, partners and teachers. Everything runs on
one laptop with no internet. All names, stories and results in the demo are invented, and
the sample Pashto stories still need checking by a native speaker and a teacher.

## Start

```
uv sync
uv run mashal demo
```

This builds a demo hub in `./demo-data` (never the school's real data) and serves it at
<http://localhost:8000>. Run the same command again to reopen it; delete `demo-data` to start
over. Every teacher's PIN is **1234**.

What the demo hub holds:

- Demo Primary School: Head Teacher, Teacher A (Grade 5), Teacher B (Grade 6), ten pupils.
- Parent consent on file for every pupil; recording consent for most.
- The sample stories and money stories, each approved by a teacher and published.
- One reading-check passage per grade, and two reading checks per pupil (September and
  December 2027) so the progress pages have something to show.
- One story Teacher A wrote, waiting for a colleague's review.

## 1. Teachers decide what children see

1. Open <http://localhost:8000/teacher/signin>, choose **Teacher B**, PIN 1234.
2. Go to **Review and approve content**. Teacher A's story "زموږ ښوونځی" is in review.
3. Open it, press **Approve**, then **Publish to pupils**. The history shows who did what.

Points to make:

- Nothing reaches a child until a teacher approves it. A teacher can't approve their own
  writing, and an AI draft needs two different teachers.
- The database itself refuses an approval that doesn't come from a teacher.
- Editing a published story makes a new version; children keep the old one until the new
  one is approved.

## 2. A shared tablet, no pupil passwords

1. Sign out, sign in as **Teacher A**, and press **Grade 5** under "Open this device".
2. The tablet now shows the Grade 5 class list. Tap a name.
3. The pupil home opens; tap 📚 for the library. The story Teacher B just published is there,
   right to left, with read-along and practice.

Points to make: children never type a password; a child can only pick a name from the class
the teacher opened; the teacher is signed out of the shared tablet automatically.

## 3. The one-minute reading check

1. On a teacher device, sign in as **Teacher A** and open **Reading check**
   (<http://localhost:8000/reading-check/>).
2. Open Grade 5: each pupil's latest words-correct-per-minute, change since September, and the
   split for girls and boys.
3. Open a pupil and start a check: the teacher taps each word read wrongly, then the last word
   reached. Fixed, versioned code scores it; AI never marks or ranks a child.

## 4. Running the school

1. Sign in as **Head Teacher** and open **Classes, pupils, teachers and consent** (`/admin`).
2. Add a class, paste a class list (one name per line), assign a teacher.
3. Open a pupil's **Consent** page: record a parent's answer on paper or spoken with a witness.
   Every change is kept; withdrawing consent is a new "No".

## 5. Looking after the hub

- `/ops/health`: one page an operator can read in a minute.
- `mashal-ops backup` copies everything to a USB stick; `mashal-ops restore-test` proves the
  newest backup restores. Updates install only if signed by the district hub, and roll back
  in one step. See [operations](operations/).

## 6. AI is off until it has earned it

`/ai/status` shows every AI feature switched off. Each one is switched on only after it
passes its published test on the hub's own hardware ([AI.md](AI.md)). With AI off, every
step above still works.
