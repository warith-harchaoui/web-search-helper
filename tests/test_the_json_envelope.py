"""
Every JSON the CLI prints is one envelope, ``{ok, data, error}``.

The suite settled the contract on 2026-12-28 (see
:mod:`web_search_helper.envelope`). ``search``, ``calibrate``, ``suggest``,
``bench`` and ``check-online`` print JSON with no option, so each prints the
envelope with no option. A failure there sets ``ok`` to false, so a program
never reads a crash as an empty answer.
"""

from __future__ import annotations

import json
from pathlib import Path

from click.testing import CliRunner

from web_search_helper.cli import main


def _index(tmp_path: Path) -> Path:
    (tmp_path / "page.md").write_text(
        "# Titre\n\nUn paragraphe sur les moteurs de recherche locaux.\n", encoding="utf-8"
    )
    out = tmp_path / "fr.php"
    built = CliRunner().invoke(
        main, ["build", str(tmp_path / "page.md"), "-o", str(out), "--lang", "fr", "--model", "hash"]
    )
    assert built.exit_code == 0, built.output
    return out


def test_search_answers_in_the_envelope(tmp_path: Path) -> None:
    result = CliRunner().invoke(main, ["search", str(_index(tmp_path)), "moteurs", "--words-only"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert set(payload) == {"ok", "data", "error"}
    assert payload["ok"] is True
    assert payload["error"] is None


def test_a_broken_index_is_a_failed_envelope(tmp_path: Path) -> None:
    broken = tmp_path / "broken.php"
    broken.write_text("<?php not an index", encoding="utf-8")
    result = CliRunner().invoke(main, ["search", str(broken), "moteurs", "--words-only"])
    assert result.exit_code == 1
    payload = json.loads(result.stdout)
    assert payload["ok"] is False
    assert payload["data"] is None
    assert payload["error"]["type"]
    assert result.stderr.startswith("Error: ")
