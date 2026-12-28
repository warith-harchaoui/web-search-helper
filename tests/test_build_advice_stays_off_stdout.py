"""
``build`` prints its result on stdout, and its advice on stderr.

The summary line (passages, windows, sections, the index written) is what a
script reads. The ann-router notice that follows is advice for a human, yet it
went to stdout too, so ``web-search-helper build … | tail -1`` read the advice
in place of the result. ``--model hash`` builds without any weights.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from click.testing import CliRunner

from web_search_helper.cli import main


def test_the_ann_router_notice_goes_to_stderr(tmp_path: Path) -> None:
    pytest.importorskip("ann_router")
    (tmp_path / "page.md").write_text(
        "# Titre\n\nUn paragraphe sur les moteurs de recherche locaux.\n", encoding="utf-8"
    )
    out = tmp_path / "fr.php"
    result = CliRunner().invoke(
        main, ["build", str(tmp_path / "page.md"), "-o", str(out), "--lang", "fr", "--model", "hash"]
    )
    assert result.exit_code == 0, result.output
    assert len(result.stdout.strip().splitlines()) == 1
    assert str(out) in result.stdout
    assert "ann-router" not in result.stdout
    assert "ann-router" in result.stderr
