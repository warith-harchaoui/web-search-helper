"""
A failure the world causes reads as one line, and a bug keeps its traceback.

A malformed ``.jsonl`` corpus made ``build`` print forty lines of
``json.decoder`` internals, which an agent cannot act on. Failures that come
from a file, the network, a missing extra or the input now print one line on
stderr (``Error: <type>: <message>``) and exit 1. Ctrl-C exits 130, the shell
convention. Any other exception is a bug in this package and still surfaces
whole, so that it gets reported.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from click.testing import CliRunner

import web_search_helper.corpus as corpus
from web_search_helper.cli import main


def _build(tmp_path: Path) -> list[str]:
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"text": "unterminated\n', encoding="utf-8")
    return ["build", str(bad), "-o", str(tmp_path / "i.php"), "--lang", "fr", "--model", "hash"]


def test_a_bad_corpus_is_one_line_on_stderr(tmp_path: Path) -> None:
    result = CliRunner().invoke(main, _build(tmp_path))
    assert result.exit_code == 1
    assert "Traceback" not in result.output
    assert result.stdout == ""
    assert result.stderr.startswith("Error: JSONDecodeError: ")
    assert len(result.stderr.strip().splitlines()) == 1


def test_ctrl_c_exits_130(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def interrupted(*_args, **_kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(corpus, "read_corpus", interrupted)
    assert CliRunner().invoke(main, _build(tmp_path)).exit_code == 130


def test_a_bug_keeps_its_traceback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*_args, **_kwargs):
        raise TypeError("a bug in this package")

    monkeypatch.setattr(corpus, "read_corpus", broken)
    result = CliRunner().invoke(main, _build(tmp_path))
    assert isinstance(result.exception, TypeError)
