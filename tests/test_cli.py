from sqlalchemy import select

from mashal import cli
from mashal.core.models import Pupil


def test_cli_sets_up_a_school(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("MASHAL_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(cli.getpass, "getpass", lambda _prompt: "2468")
    cli.main(["school", "add", "Test School", "--district", "Khyber"])
    cli.main(["teacher", "add", "--school", "1", "--name", "T"])
    cli.main(["class", "add", "--school", "1", "--name", "5A", "--grade", "5", "--teacher", "1"])
    csv = tmp_path / "list.csv"
    csv.write_text("name,sex\nملالۍ,girl\nاحمد,boy\n,\n", encoding="utf-8")
    cli.main(["pupils", "import", "--class", "1", str(csv)])
    assert "2 pupils added" in capsys.readouterr().out

    with cli._session() as db:
        pupils = db.scalars(select(Pupil).order_by(Pupil.id)).all()
        assert [(p.display_name, p.sex) for p in pupils] == [("ملالۍ", "girl"), ("احمد", "boy")]
