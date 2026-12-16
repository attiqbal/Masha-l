import plistlib
import subprocess
from pathlib import Path

import pytest

OPS = Path(__file__).resolve().parents[2] / "ops"


def fill(text):
    return (
        text.replace("@HOME@", "/usr/local/mashal")
        .replace("@USER@", "hub")
        .replace("@PORT@", "8000")
    )


@pytest.mark.parametrize(
    "name", ["org.mashal.hub.plist", "org.mashal.nightly.plist", "org.mashal.mdns.plist"]
)
def test_launchd_jobs_are_valid_plists(name):
    job = plistlib.loads(fill((OPS / "service" / name).read_text()).encode())
    assert job["Label"] == name.removesuffix(".plist")
    assert job["UserName"] == "hub"
    cmd = job["ProgramArguments"][-1]
    assert ". /usr/local/mashal/mashal.env" in cmd and "/current/venv/bin/" in cmd


def test_hub_job_restarts_and_starts_at_boot():
    job = plistlib.loads(fill((OPS / "service" / "org.mashal.hub.plist").read_text()).encode())
    assert job["RunAtLoad"] and job["KeepAlive"] and job["ThrottleInterval"] >= 5
    assert job["ProgramArguments"][-1].endswith("mashal-ops serve --port 8000")


def test_nightly_job_runs_at_night():
    job = plistlib.loads(fill((OPS / "service" / "org.mashal.nightly.plist").read_text()).encode())
    assert job["StartCalendarInterval"] == {"Hour": 2, "Minute": 30}
    assert job["ProgramArguments"][-1].endswith("mashal-ops nightly")


def test_systemd_units_use_the_same_commands():
    unit = fill((OPS / "service" / "mashal.service").read_text())
    assert "ExecStart=/usr/local/mashal/current/venv/bin/mashal-ops serve --port 8000" in unit
    assert "Restart=always" in unit
    timer = (OPS / "service" / "mashal-nightly.timer").read_text()
    assert "Persistent=true" in timer  # runs after a power cut if 02:30 was missed


@pytest.mark.parametrize("script", ["install.sh", "make-kit.sh"])
def test_scripts_parse(script):
    assert subprocess.run(["bash", "-n", str(OPS / script)]).returncode == 0  # noqa: S603, S607
