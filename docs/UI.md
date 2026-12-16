# Masha'l look and feel (design system)

One stylesheet, `mashal/web/static/base.css`, styles every page: pupils', teachers' and the hub
operator's. Area stylesheets (library, reading check, subjects) only add what is special to them
and use the same tokens. Screenshots before and after the December 2026 redesign are in
`docs/screenshots/redesign/`.

## Who the pages are for

| Who | Device | What matters |
|---|---|---|
| Pupils, Grades 5–6 | cheap shared Android tablets, maybe e-paper | Pashto, right to left, big things to tap, pictures and words together, never a frightening red screen |
| Teachers | the same tablets or a phone | plain English, one obvious next step per page, few words, nothing that looks like it can break |
| Operator / head teacher | the hub computer | a clear state for each check and the one thing to do about it |

## Rules

- **Right to left first.** Only logical CSS properties (`margin-inline-start`, `inset-inline-end`,
  `border-block-end` ...). Pupil pages are `dir="rtl" lang="ps"`; teacher pages set
  `dir="ltr" lang="en"`; mixed lines use `dir="auto"` or a `<span lang dir>`.
- **Fonts.** Noto Naskh Arabic is bundled (no internet) and limited with `unicode-range` to
  Arabic script, so Latin letters and digits in the same line use the tablet's sans font.
- **Touch.** Anything you can tap is at least 48 px high (`--tap`). Pupils' choices are bigger:
  quiz answers are whole rows (≥ 56 px) you can tap anywhere on, name buttons 80 px, subject
  tiles 168 px.
- **Calm colour.** One brand colour (the flame, `--brand`). States come as a soft fill with a
  word: green `ok` for done, amber `attn` for "look at this", blue `info` for notes, red `bad`
  only for a real error. A pupil's wrong answer is amber with "try again", never red. Colour never
  carries meaning alone: every state also has a word or a mark (✔ / ✘), which e-paper needs.
- **No JavaScript needed.** Pages are server-rendered forms and links. `display.js` only adds the
  `epaper` class and shows the offline note; everything works without it.
- **Offline cue.** Under the app bar, `base.html` has a hidden note. When the tablet loses Wi-Fi,
  `display.js` shows it ("No Wi-Fi: your answers stay on this tablet"); nothing is sent.
- **E-paper.** `display.css` turns every component into black on white with thick borders, no
  shadows, no motion (see [TABLET.md](TABLET.md)).
- **Demo hub.** `mashal demo` builds a school called "Demo Primary School" (`is_demo_hub()`).
  On it, the hub health page explains that backups and encryption are set up at install and shows
  those checks as "Set up at install" instead of "Act now". A real school hub keeps its warnings.

## Tokens (`:root` in base.css)

| Token | Use |
|---|---|
| `--brand`, `--brand-dark`, `--brand-soft`, `--brand-line` | buttons, app bar, links, selected answer |
| `--ink`, `--muted`, `--bg`, `--surface`, `--line`, `--line-strong` | text and surfaces (muted text is 7:1 on the page) |
| `--ok`, `--attn`, `--info`, `--bad` (+ `-soft`) | states, always with a word |
| `--r-sm`, `--r`, `--r-lg`, `--tap`, `--shadow` | shape and size |

Older names (`--accent`, `--card`) still work.

## Components

| Class | What |
|---|---|
| `header.top` / `.brand` / `.nav` | the app bar; any links, `<nav>` or sign-out form in `{% block nav %}` become pills |
| `button`, `.button`, `.secondary`, `.large` | primary, outline and big buttons; buttons in table rows are outline |
| `.card`, `.dash`, `.hero`, `.empty` | surfaces: card, teacher tool grid, centred message, empty state |
| `.notice` (`.attn`, `.ok`), `p.error` | note boxes |
| `.badge` (`.ok`, `.warn`/`.attn`, `.bad`, `.info`, `.ai`) | small state words |
| `.tiles` / `.tile.subject-<key>` | pupil subject tiles, one colour stripe per subject |
| `.names` | the pupil's "tap your name" list |
| `.stack`, `.row`, `form.inline` | form layouts (labels above fields) |
| `.tabs` | status filters as pills |

Map pictures in quizzes (`/static/subjects/<key>/maps/*.svg`) are drawn inline with
`inline_map()`, because an `<img>` cannot see the map colours in geo.css and draws black.
