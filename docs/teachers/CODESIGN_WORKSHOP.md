# Teacher co-design workshop kit

A two-day workshop where the pilot teachers shape Masha'l before teaching starts. Planned for
Q1 (June to August 2027), before the 31 August go/no-go gate ([PLAN.md](../PLAN.md)). The
budget allows for **nine teachers** (about $250 each), three from each pilot school.

Teachers are co-designers, not trainees: the workshop ends with decisions *they* made, written
into the plan, the style guide and the hub's content.

## Before the workshop

| When | What | Who |
| --- | --- | --- |
| 4 weeks before | Invite three Grade 5 to 6 teachers per pilot school, including women teachers from girls' schools. Agree the venue, travel and separate or shared sessions with the schools and families. | Field coordinator |
| 3 weeks before | Written agreement per teacher: honorarium, what their work is used for, CC BY for what they write, their right to be credited or not. | Field coordinator |
| 2 weeks before | Ask each teacher to bring the current Grade 5 and Grade 6 **Pashto textbooks** and two stories their pupils like. | Field coordinator |
| 1 week before | Demo hub running on a laptop (`uv run mashal demo`), eight tablets, printed copies of the ten draft passages, the scope and sequence and the style guide. Test the Wi-Fi in the room. | Developer, operator |
| Day before | Print the handouts below; set out tables for three groups of three. | Coordinator |

**Materials:** demo hub and tablets with headsets; the Pashto textbooks; printed passages
(`mashal/library/content/passages/`) with a review sheet each; chart paper and markers; phones
for trial recordings; the [scope and sequence](SCOPE_AND_SEQUENCE.md),
[style guide](CONTENT_STYLE_GUIDE.md) and [quick start](QUICK_START.md) in print.

## Day 1: what our pupils need

| Time | Session | Outcome |
| --- | --- | --- |
| 09:00 | **Welcome and ground rules.** Who we are; Masha'l is new and unfinished; teachers decide. Agree how decisions are made (majority, with disagreements written down). | Agreed ground rules |
| 09:30 | **Our pupils.** In school groups: describe three pupils who are behind (no names). What can they read? What stops them? Share. | A list of real needs |
| 10:30 | Break | |
| 10:45 | **Try the hub as a pupil.** Sign in on a tablet, read a sample story with the recording, do practice. Note what confuses you. | Feedback list (UI and Pashto labels) |
| 11:45 | **Try the reading check.** In pairs, one reads a draft passage, one marks it in the hub. Swap. Discuss: is one minute right? Is the 95% / 90% band sensible? | Decisions on check procedure |
| 13:00 | Lunch and prayer | |
| 14:00 | **Map the textbooks.** Each group takes one strand of the [mapping table](SCOPE_AND_SEQUENCE.md#7-mapping-to-the-grade-5-to-6-pashto-curriculum), finds the Grade 5 and 6 textbook lessons it supports, and fills the right-hand column. | Completed mapping table |
| 15:15 | Break | |
| 15:30 | **The five levels and the daily session.** Walk through the levels and the 30-minute plan. Would this work in your timetable? Where does the session go? What happens when Grade 5 moves to Grade 6 mid-year? | Agreed timetable slot and calendar decision |
| 16:30 | Close: what we decided today | Decisions written on the wall |

## Day 2: what our pupils read

| Time | Session | Outcome |
| --- | --- | --- |
| 09:00 | **Review the drafts.** Each native-speaker teacher reviews three or four of the ten draft passages with the review checklist ([style guide](CONTENT_STYLE_GUIDE.md#review-checklist)). Mark corrections on paper; the developer enters them as new versions, and teachers record their check in **Pashto checks**. | Ten passages corrected or flagged |
| 10:30 | Break | |
| 10:45 | **Spelling and dialect decisions.** Open the KP Grade 5 Pashto textbook and note how it spells the word endings (ے or ی, ۀ or ه). Agree the house spelling, words where spoken Khyber Pashto and textbook Pashto differ (fill in the [dialect word list](../context/DIALECT_WORDLIST.csv), one column per tehsil), and names to use. | Decisions written into the style guide, section 4, and the word list |
| 11:30 | **Write a money story.** In threes: "needs and wants" for Level 3 to 4, using the story planning sheet. Check the sums. | At least three new money stories |
| 13:00 | Lunch and prayer | |
| 14:00 | **Record and time a story.** One teacher records a story on a phone; try the read-along timing page. Agree who records which stories during Q1. | Recording plan |
| 14:45 | **Elders' stories.** Talk through consent, credit choices and withdrawal ([style guide](CONTENT_STYLE_GUIDE.md#6-elders-recordings)). Which elders, which stories, who asks them? What should the advisory council be asked? | Questions for the council |
| 15:30 | Break | |
| 15:45 | **Plan the summer's writing.** Share out the 40 stories and 200 practice items due by 31 August: who writes, who reviews whom, deadlines. | Writing plan with names and dates |
| 16:30 | **Feedback and close.** Feedback form; next meeting date. | Forms collected |

If women and men teachers meet separately, run the same programme twice and merge the
decisions by phone afterwards; nobody's decision is lost because they could not be in the room.

## Handouts

### A. Passage review sheet (one per passage)

```
Passage id: ______________   Reviewer: ______________   Date: ________
Native Pashto speaker?  yes / no      Did you write this passage?  yes / no (must be no)

1. Spelling mistakes (word, correct spelling):
2. Grammar mistakes (sentence, correction):
3. Words pupils in our area would not know:
4. Right level? too easy / right / too hard     Why:
5. Anything that would upset or shame a pupil or family?
6. Money sums correct?  yes / no / not a money text
7. Verdict:  reads correctly / needs a fix
```

### B. Story planning sheet

```
Level: ___   Kind: story / money story / passage   Money idea (if any): ______________
Setting:                       Characters (a girl and a boy at least):
What happens (3 to 5 steps):
The sum in the story and its answer:
Question 1 (who / what / where):
Question 2 (why / what do you think):
Question 3 (sum, money stories):
Source if adapted (title, author, where from, licence):
```

### C. Feedback form

```
1. What will work in your classroom?
2. What will not work, and what should change?
3. Was anything in the hub confusing? Which screen?
4. Do you agree with the five levels?  yes / partly / no   Comment:
5. Do you want to be named as an author of what you wrote?  yes / no
6. Anything else:
```

## After the workshop

- The coordinator types up every decision; the developer updates the scope and sequence, the
  style guide and the passages, and records which teacher checked each text.
- Teachers who asked to be credited are added as authors on their stories.
- Questions for the village advisory councils go to their next meeting.
- Teachers get a copy of the quick start and the agreed timetable before baseline checks.
