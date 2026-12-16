# Moving content to and from Kolibri

Masha'l aims not to lock schools in. Teacher-approved content can move to
[Kolibri](https://learningequality.org/kolibri/), and HTML5 content from a Kolibri channel
can come into Masha'l for teachers to review.

## Export

```
uv run mashal kolibri export ./kolibri-export
```

This writes the folder layout that the ricecooker "line-by-line" CSV chef reads
([ricecooker](https://github.com/learningequality/ricecooker), `utils/metadata_provider.py`):

- `Channel.csv`: one row with the channel's title, description, source id and language.
- `Content.csv`: one row per grade folder and per item, with the columns `Path *`, `Title *`,
  `Source ID`, `Description`, `Author`, `Language`, `License ID *`, `License Description`,
  `Copyright Holder`, `Thumbnail`.
- `mashal/grade-N/<kind>-<id>-v<version>.zip`: each published item as an HTML5 app
  (`index.html`, right to left, with its comprehension questions, and `style.css`).

Only **published** content is exported. Drafts, pupils' data and reading-check results never
leave the hub this way. Licences are written as Kolibri licence ids (`CC BY` by default).

Not yet: recorded audio and read-along timing, and Kolibri exercises (practice questions are
exported as a list on the page, not as scored exercises).

## Import

```
uv run mashal kolibri import ./some-channel [--grade 5] [--kind story]
```

Reads a folder in the same layout. Each HTML5 app's heading, paragraphs and question list
become a **draft** made by the system, keeping its source id, licence and author. Teachers then
review and approve it as usual; nothing imported reaches pupils on its own. Rows that are not
HTML5 apps (videos, PDFs, exercises) are listed as skipped.

Checked: ricecooker's own `CsvMetadataProvider` and `linecook.build_ricecooker_json_tree`
read the export of the demo hub into a channel tree of grade topics and HTML5 nodes with
`CC BY` licences. Not yet checked: an actual upload to Kolibri Studio and import into a
Kolibri device. Do that before relying on it.
