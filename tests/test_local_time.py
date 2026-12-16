from datetime import UTC, date, datetime

from mashal.web import local


def test_times_show_in_pakistan_time_by_default(monkeypatch):
    monkeypatch.delenv("MASHAL_TIMEZONE", raising=False)
    at = datetime(2027, 9, 1, 4, 30, tzinfo=UTC)
    assert local(at) == "2027-09-01 09:30"
    assert local(at.replace(tzinfo=None)) == "2027-09-01 09:30"  # SQLite gives naive UTC


def test_late_evening_utc_is_the_next_school_day(monkeypatch):
    monkeypatch.delenv("MASHAL_TIMEZONE", raising=False)
    assert local(datetime(2027, 9, 1, 20, 0, tzinfo=UTC), "%Y-%m-%d") == "2027-09-02"


def test_other_time_zone_and_plain_dates(monkeypatch):
    monkeypatch.setenv("MASHAL_TIMEZONE", "Asia/Kabul")
    assert local(datetime(2027, 9, 1, 4, 30, tzinfo=UTC)) == "2027-09-01 09:00"
    assert local(date(2027, 9, 1), "%d %b") == "01 Sep"
    assert local(None) == ""
