"""A corpus folder reads its JSONL files too, as the README promises."""

from __future__ import annotations

from pathlib import Path

from web_search_helper.corpus import read_corpus


def test_a_folder_of_jsonl_and_markdown_reads_both(tmp_path: Path) -> None:
    (tmp_path / "a.jsonl").write_text(
        '{"text": "Six aveugles touchent un éléphant.", "doc": "Contes"}\n', encoding="utf-8"
    )
    (tmp_path / "b.md").write_text("# Fables\n\nLe corbeau ouvre le bec.\n", encoding="utf-8")
    texts = [p.text if hasattr(p, "text") else p["text"] for p in read_corpus(tmp_path)]
    assert any("aveugles" in t for t in texts)
    assert any("corbeau" in t for t in texts)


def test_build_without_the_embed_extra_says_what_to_install(tmp_path: Path, monkeypatch) -> None:
    """A base install met a traceback ending in "No module named
    'sentence_transformers'", naming neither the extra nor --model hash."""
    import sys

    from click.testing import CliRunner

    from web_search_helper.cli import main

    monkeypatch.setitem(sys.modules, "sentence_transformers", None)
    (tmp_path / "c.jsonl").write_text('{"text": "Un passage.", "doc": "D"}\n', encoding="utf-8")
    result = CliRunner().invoke(main, ["build", str(tmp_path), "-o", str(tmp_path / "i.php"), "--lang", "fr"])
    assert result.exit_code == 1
    assert "[embed]" in result.output and "--model hash" in result.output
    assert "Traceback" not in result.output


def test_a_folder_reads_in_path_order_hidden_files_included(tmp_path: Path) -> None:
    """Passages come in path order, part by part: ``a/b.md`` before ``a-b.md``.

    Sorting the paths as strings puts ``a-b.md`` first ("-" sorts before "/").
    Dot files and dot folders are read, as ``Path.rglob`` always read them.
    """
    files = {
        "z.jsonl": '{"text": "zeta", "doc": "Z"}\n',
        "a-b.md": "alpha dash\n",
        "a/b.md": "alpha slash\n",
        "a/c.markdown": "alpha markdown\n",
        ".hidden.md": "hidden file\n",
        ".d/x.txt": "hidden folder\n",
        "a/skip.py": "print('not a passage')\n",
    }
    for name, text in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text, encoding="utf-8")
    texts = [p.text for p in read_corpus(tmp_path)]
    assert texts == ["hidden folder", "hidden file", "alpha slash", "alpha markdown", "alpha dash", "zeta"]
