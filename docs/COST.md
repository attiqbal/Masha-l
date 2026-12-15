# Cost per pupil: a hub in the school versus cloud AI

**All figures are estimates for planning, not measured costs.** Prices were checked on
15 December 2026 (sources below) and will change. Hardware is spread over four years, a
planning assumption. The pilot serves about 180 pupils in three schools (docs/PLAN.md).

## The short answer

- Both designs need the same tablets, headsets, Wi-Fi and local operators, so those costs do
  not decide between them.
- What differs is where the AI runs. A hub costs about **$8 per pupil a year** whether it is
  used a little or a lot. Cloud speech recognition costs about **$0.016 per minute of a child
  reading aloud**, so a daily reading session of 5 to 15 minutes would cost about
  **$14 to $43 per pupil a year**.
- The two cost the same at about **3 minutes of listening per pupil per school day**. Above
  that, the hub is cheaper, and the gap grows as pupils read more.
- Cloud text AI (drafting practice, answering questions) is cheap: well under $1 a year for a
  whole school. Money is not the reason to keep it local. Connection and children's data are.

## Year-one pilot costs that both designs share

From the year-one budget (docs/PLAN.md), per year with hardware over four years:

| Item | Pilot cost | Per year | Per pupil per year |
| --- | ---: | ---: | ---: |
| 24 reading devices, headsets, cases | $3,840 | $960 | $5.33 |
| Wi-Fi, lockable cabinet, battery backup (3 schools) | $1,500 | $375 | $2.08 |
| Local operators (two per school) | $1,440 | $1,440 | $8.00 |
| **Shared total** | | | **about $15.40** |

## The part that differs

**Masha'l hubs.** Three school hubs ($4,200) and one district hub ($1,400), including backup
drives, are $5,600, or **$1,400 a year: about $7.80 per pupil**. Electricity for a Mac mini
running school hours is roughly $10 a year per hub (an estimate; it depends on local tariffs).
After that, more use costs nothing: more reading, more questions, adults after school.

**Cloud AI**, for the same uses:

| Use | Cloud price | Assumed use | Per pupil per year |
| --- | --- | --- | ---: |
| Reading assist (speech recognition while a child reads aloud) | $0.016 per minute (standard rate, first 500,000 minutes a month) | 5 min a day, 180 days | $14.40 |
| | | 10 min a day | $28.80 |
| | | 15 min a day | $43.20 |
| Practice drafting (text model) | from $0.10 per million input tokens and $0.50 per million output tokens | 200 drafts a year, about 2,000 tokens each | under $0.01 |
| Mobile data to reach the cloud | from about $0.12 per GB | about 1.3 GB a pupil for 15 min of audio a day | about $0.16 |
| A 4G router per school, with a monthly bundle | not priced here | | |

Break-even: $7.80 ÷ $0.016 ≈ 490 minutes per pupil per year, which is **about 2.7 minutes per
school day**.

## What the numbers leave out

- **No signal, no lesson.** Many target schools have weak or no mobile signal. Cloud AI stops
  when the signal does, and the cost above buys nothing then. The hub works with no internet.
- **Children's voices.** Cloud speech recognition sends recordings of children reading to a
  company abroad. Masha'l's rule is that children's recordings never leave the school and are
  never used to train a model. A cloud design would break that rule, whatever it costs.
- **Pashto quality.** Commercial cloud speech models handle Pashto poorly today, and the
  school cannot fix that. A local open model can be tuned and tested on Pashto (docs/DESIGN.md,
  AI release tests).
- **Lock-in and currency risk.** Cloud prices are set in dollars by the provider, and can change
  or end. A hub is bought once.
- **AI that has not earned its place is off.** On the hub, reading assist stays off until it
  passes its release test, so the hub cost above is partly a cost of being ready. If the test
  fails, teachers mark reading checks by hand, and that costs no AI money in either design.

## District scale

The district rollout plan will cost this with real numbers from the pilot. The pattern to
expect: a hub's cost is per school, not per pupil, so a school with more pupils lowers the
per-pupil cost (a hub serving 360 pupils is about $3.90 per pupil a year). Cloud speech cost
rises in step with every pupil and every minute.

## Sources (checked 15 December 2026)

- Cloud speech-to-text list price, standard recognition, V2 API, $0.016 per minute for the first
  500,000 minutes a month: [Google Cloud Speech-to-Text pricing](https://cloud.google.com/speech-to-text/pricing/).
  A comparable live-transcription price elsewhere is $0.017 per minute:
  [OpenAI API pricing](https://developers.openai.com/api/docs/pricing).
- Cheapest listed text model, $0.10 input and $0.50 output per million tokens:
  [OpenAI API pricing](https://developers.openai.com/api/docs/pricing).
- Mobile data in Pakistan from $0.12 per GB (a starting price, not an average):
  [MEA Tech Watch, January 2026](https://meatechwatch.com/2026/01/09/pakistan-ranks-among-regions-most-affordable-mobile-data-markets/).
- Hub, device and operator costs: the year-one budget in [PLAN.md](PLAN.md).
