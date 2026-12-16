import csv
import zipfile

from sqlalchemy import select

from mashal import cli
from mashal.core import content as wf
from mashal.core.kolibri import CONTENT_HEADER, export_channel, import_channel
from mashal.core.models import Teacher


def _publish(db, title, body, *, kind="story", grade=5, data=None):
    t = {x.name: x for x in db.scalars(select(Teacher))}
    v = wf.create_item(
        db, wf.Actor.of(t["Teacher A"]), kind=kind, title=title, body=body, grade=grade, data=data
    )
    wf.submit_for_review(db, v, wf.Actor.of(t["Teacher A"]))
    wf.review(db, v, wf.Actor.of(t["Teacher B"]), approve=True)
    wf.publish(db, v, wf.Actor.of(t["Teacher B"]))
    return v


def test_export_writes_ricecooker_channel(db, demo, tmp_path):
    t = db.scalars(select(Teacher)).first()
    story = _publish(
        db,
        "د اوبو کیسه",
        "لومړی پاراګراف.\n\nدوهم <پاراګراف>.",
        data={"questions": [{"ps": "اوبه چېرته دي؟"}], "licence": "CC-BY-4.0"},
    )
    wf.create_item(db, wf.Actor.of(t), kind="story", title="draft only", grade=5)  # not exported
    n = export_channel(db, tmp_path)
    assert n == 1

    with (tmp_path / "Channel.csv").open(encoding="utf-8") as fh:
        assert list(csv.DictReader(fh))[0]["Title"] == "Masha'l"
    with (tmp_path / "Content.csv").open(encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        assert reader.fieldnames == CONTENT_HEADER
        rows = {r["Path *"]: r for r in reader}
    assert rows["mashal/grade-5"]["Title *"] == "Grade 5"
    path = f"mashal/grade-5/story-{story.item_id}-v1.zip"
    assert rows[path]["License ID *"] == "CC BY"
    assert rows[path]["Source ID"] == f"mashal:story:{story.item_id}:v1"

    with zipfile.ZipFile(tmp_path / path) as z:
        page = z.read("index.html").decode()
    assert 'dir="rtl"' in page and "لومړی پاراګراف." in page
    assert "&lt;پاراګراف&gt;" in page  # text is escaped
    assert "اوبه چېرته دي؟" in page


def test_round_trip_imports_as_drafts_only(db, demo, tmp_path):
    _publish(db, "کیسه", "یوه کرښه.\n\nبله کرښه.", data={"questions": [{"ps": "پوښتنه؟"}]})
    _publish(db, "متن", "د لوستلو متن.", kind="passage", grade=6)
    export_channel(db, tmp_path)
    before = len(wf.published(db))

    report = import_channel(db, tmp_path)
    assert len(report.drafts) == 2 and report.skipped == []
    by_kind = {v.item.kind: v for v in report.drafts}
    story = by_kind["story"]
    assert story.status == "draft" and story.title == "کیسه"
    assert story.body == "یوه کرښه.\n\nبله کرښه."
    assert story.data["questions"] == [{"ps": "پوښتنه؟"}]
    assert story.item.grade == 5 and by_kind["passage"].item.grade == 6
    assert len(wf.published(db)) == before  # nothing imported is visible to pupils


def test_import_skips_what_it_cannot_read(db, demo, tmp_path):
    chan = tmp_path / "other"
    chan.mkdir()
    (chan / "video.mp4").write_bytes(b"x")
    with zipfile.ZipFile(chan / "app.zip", "w") as z:
        z.writestr("index.html", "<html><body><h1>T</h1><p>Some text</p></body></html>")
    with zipfile.ZipFile(chan / "empty.zip", "w") as z:
        z.writestr("readme.txt", "no page")
    with (tmp_path / "Content.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(CONTENT_HEADER)
        w.writerow(["other", "Folder"] + [""] * 8)
        w.writerow(["other/video.mp4", "Video"] + [""] * 8)
        w.writerow(["other/app.zip", "App", "", "", "Someone", "ps", "CC BY-SA"] + [""] * 3)
        w.writerow(["other/empty.zip", "Empty"] + [""] * 8)
        w.writerow(["../../etc/x.zip", "Escape"] + [""] * 8)
    report = import_channel(db, tmp_path, grade=6)
    assert [v.title for v in report.drafts] == ["App"]
    assert report.drafts[0].data["licence"] == "CC BY-SA"
    assert len(report.skipped) == 3


def test_cli_export(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("MASHAL_DATA_DIR", str(tmp_path / "hub"))
    cli.main(["kolibri", "export", str(tmp_path / "out")])
    assert "Exported 0" in capsys.readouterr().out
    assert (tmp_path / "out" / "Content.csv").exists()
