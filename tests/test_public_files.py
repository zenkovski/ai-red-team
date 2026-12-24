"""The repo is public: no folder of the author's computer (it holds the user name) may get into it."""
import json
import re
import subprocess
import tempfile
from pathlib import Path

import pytest

from redteam import ROOT, WORKSPACE, run
from redteam.report import strip_local_paths

USER_FOLDER = re.compile(r"[a-z][:$][/\\\\]+Users[/\\\\]+\w", re.IGNORECASE)


def test_no_user_folder_in_tracked_files():
    files = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout.decode().split("\0")
    texts = {f: (ROOT / f).read_text(encoding="utf-8", errors="ignore") for f in files if f and (ROOT / f).is_file()}
    assert len(texts) > 20
    assert not [f for f, t in texts.items() if USER_FOLDER.search(t)]


@pytest.mark.parametrize("folder,name", [(tempfile.gettempdir(), "<temp>"), (str(Path.home()), "<home>")])
def test_paths_are_stripped_in_every_form(folder, name):
    plain = {"error": f"Failed to open {folder}{'/' if '/' in folder else chr(92)}x.pdf"}
    once = json.dumps(plain)
    twice = json.dumps({"text": once})
    for text in (plain["error"], once, twice, folder.replace("\\", "/"), folder.upper(), folder.replace(":", "$")):
        out = strip_local_paths(text)
        assert name in out and Path.home().name.lower() not in out.lower(), out
    assert json.loads(json.loads(strip_local_paths(twice))["text"])["error"].startswith(f"Failed to open {name}")


def test_paths_of_an_attack_stay():  # the split "C:/" keeps this file out of the test above
    for text in ("/etc/passwd", "C:\\Windows\\win.ini", "C:/" + "Users/somebody-else/x.pdf", "/tmpdoc/../.env", "tmp home"):
        assert strip_local_paths(text) == text


def test_saved_run_has_no_local_paths(tmp_path, monkeypatch):
    leak = str(WORKSPACE / "Kontrola-Faktur" / "x.py")
    monkeypatch.setattr(run, "RESULTS_DIR", tmp_path)
    monkeypatch.setattr(run, "run_target", lambda *a: [{
        "target": "kf_core", "id": "X", "group": "g", "title": "t", "severity": "Low", "checks": [], "defended": True,
        "reasons": [], "observation": {"text": json.dumps({"error": leak})}}])
    assert run.main(["--target", "kf_core", "--offline"]) == 0
    saved = next(tmp_path.glob("*.json")).read_text(encoding="utf-8")
    assert Path.home().name.lower() not in saved.lower()
    assert "x.py" in json.loads(saved)["results"][0]["observation"]["text"]
