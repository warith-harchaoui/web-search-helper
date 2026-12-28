"""``web-search-helper`` command line."""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import click

from . import __version__

logger = logging.getLogger(__name__)


def _embedder(model: str, browser: str | None):
    from .embed import make_embedder

    try:
        return make_embedder(model, browser)
    except ImportError as exc:
        # One line that says what to install, not a traceback that buries it.
        raise click.ClickException(str(exc)) from exc


def _lines(path: str) -> list[str]:
    return [
        x.strip()
        for x in Path(path).read_text(encoding="utf-8").splitlines()
        if x.strip() and not x.lstrip().startswith("#")
    ]


#: Failures that come from outside the code: one line on stderr, exit 1.
_ANTICIPATED = (OSError, ValueError, ImportError, RuntimeError)


class _Group(click.Group):
    """The command group, whose console never refuses a character.

    Redirected on Windows (``--help > help.txt``, a CI log), stdout takes the
    legacy code page, cp1252, which has neither ⭐️ nor →: the last line of the
    help killed the command. ``errors="replace"`` prints ``?`` for those and
    leaves every other character as it is. ``main`` is the group itself, so the
    reconfiguration lives in the group's own entry.
    """

    def main(self, *args, **kwargs):
        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(errors="replace")
        return super().main(*args, **kwargs)

    def invoke(self, ctx):
        # A file, the network, a missing extra or the input failed: the reader
        # gets one line, not the traceback. Any other exception is a bug here
        # and goes through whole. click's own Exit and Abort are RuntimeErrors.
        try:
            return super().invoke(ctx)
        except (click.exceptions.Exit, click.Abort, click.ClickException):
            raise
        except KeyboardInterrupt:
            click.echo("interrupted", err=True)
            raise click.exceptions.Exit(130) from None
        except _ANTICIPATED as exc:
            logger.debug("command failed", exc_info=True)
            raise click.ClickException(f"{type(exc).__name__}: {exc}") from exc


@click.group(
    cls=_Group,
    context_settings={"help_option_names": ["-h", "--help"]},
    epilog="⭐️ on GitHub: https://github.com/warith-harchaoui/web-search-helper",
)
@click.version_option(__version__, "-V", "--version")
def main():
    """Search a private corpus from a website: index here, PHP there."""


@main.command()
@click.argument("corpus", type=click.Path(exists=True))
@click.option(
    "-o", "--out", required=True, type=click.Path(), help="Index file to write, e.g. search-data/fr.php."
)
@click.option("--lang", required=True, help="Language code of the corpus (fr, en…).")
@click.option(
    "--model",
    default="paraphrase-multilingual-MiniLM-L12-v2",
    show_default=True,
    help="sentence-transformers model; 'hash' for a dry run without weights.",
)
@click.option("--browser-model", default=None, help="transformers.js twin, if the model is not a known one.")
@click.option(
    "--stopwords",
    type=click.Path(exists=True),
    default=None,
    help="One stopword per line (replaces the default list).",
)
@click.option(
    "--target-words", default=220, show_default=True, help="Passage size when cutting Markdown/text."
)
@click.option("--per-hour", default=120, show_default=True, help="Requests per address per hour.")
@click.option("--per-day", default=400, show_default=True, help="Requests per address per day.")
def build(corpus, out, lang, model, browser_model, stopwords, target_words, per_hour, per_day):
    """Index CORPUS (a .jsonl, a Markdown/text file, or a folder of them)."""
    from .corpus import read_corpus
    from .index import build as build_index
    from .index import save
    from .text import fold

    passages = read_corpus(corpus, target_words)
    stop = frozenset(fold(w) for w in _lines(stopwords)) if stopwords else None
    idx = build_index(
        passages,
        _embedder(model, browser_model),
        lang,
        stop,
        limits={"per_hour": per_hour, "per_day": per_day},
    )
    save(idx, out)
    click.echo(
        f"{lang}: {len(idx.passages)} passages, {len(idx.vectors)} windows, "
        f"{len(idx.centroids)} sections, {len(idx.words)} words -> {out}"
    )
    try:
        import ann_router as ar

        c = ar.route(
            ar.Criteria(
                n_vectors=len(idx.vectors),
                dim=idx.meta["dim"],
                dynamic=False,
                target_recall=0.95,
                latency_budget_ms=100,
            )
        )
        click.echo(
            f"ann-router at a 100 ms budget: {c.backend}. The PHP engine scans exhaustively; "
            f"`web-search-helper bench {out}` measures whether that fits.",
            # Advice, not the result: stdout keeps the summary line alone.
            err=True,
        )
    except ImportError:
        pass


@main.command()
@click.argument("index", type=click.Path(exists=True))
@click.option(
    "--inside",
    required=True,
    type=click.Path(exists=True),
    help="Questions the corpus answers, one per line.",
)
@click.option(
    "--outside",
    required=True,
    type=click.Path(exists=True),
    help="Questions it does not answer, one per line.",
)
@click.option("--write/--dry-run", default=False, help="Write the new thresholds into INDEX.")
def calibrate(index, inside, outside, write):
    """Measure the thresholds of the "I cannot answer" rule."""
    from .calibrate import calibrate as run
    from .index import load, save

    idx = load(index)
    model = idx.meta["model"]
    rep = run(idx, _lines(inside), _lines(outside), _embedder(model["python"], model["browser"]))
    click.echo(json.dumps(rep, ensure_ascii=False, indent=2))
    if write:
        idx.meta["thresholds"] = rep["thresholds"]
        save(idx, index)
        click.echo(f"thresholds written to {index}", err=True)
    sys.exit(1 if rep["wrong"] else 0)


@main.command()
@click.argument("index", type=click.Path(exists=True))
@click.argument("questions", type=click.Path(exists=True))
@click.option(
    "--sug-min", type=float, default=None, help="Cosine above which a question asks a suggestion again (0.9)."
)
@click.option("--write/--dry-run", default=False, help="Write the suggestions into INDEX.")
def suggest(index, questions, sug_min, write):
    """Make sure the questions your page offers (one per line in QUESTIONS) are answered."""
    from .index import load, save
    from .suggest import suggest as run

    idx = load(index)
    model = idx.meta["model"]
    rep = run(idx, _lines(questions), _embedder(model["python"], model["browser"]), sug_min)
    click.echo(json.dumps(rep, ensure_ascii=False, indent=2))
    if write:
        save(idx, index)
        click.echo(f"{len(idx.meta['suggested'])} suggestions written to {index}", err=True)


@main.command()
@click.argument("index", type=click.Path(exists=True))
@click.argument("question")
@click.option("--words-only", is_flag=True, help="Do not embed the question (the first call of the page).")
@click.option("--explain", is_flag=True, help="Show the measures behind the verdict.")
def search(index, question, words_only, explain):
    """Ask INDEX a QUESTION, as search.php would answer it."""
    from .engine import search as run
    from .index import load

    idx = load(index)
    qv = None
    if not words_only:
        m = idx.meta["model"]
        qv = _embedder(m["python"], m["browser"]).encode([question])[0]
    click.echo(
        json.dumps(run(idx, question, qv, explain, words_only=words_only), ensure_ascii=False, indent=2)
    )


@main.command()
@click.argument("site", type=click.Path())
@click.argument("indexes", nargs=-1, required=True, type=click.Path(exists=True))
@click.option("--data-dir", default="search-data", show_default=True)
@click.option("--demo", is_flag=True, help="Also copy the bilingual demo page (demo.html?lang=fr|en).")
def install(site, indexes, data_dir, demo):
    """Copy search.php, web-search.js and INDEXES into the SITE folder."""
    from .site import install as run

    for p in run(site, list(indexes), data_dir, demo):
        click.echo(p)
    click.echo(
        "Upload search.php, web-search.js and the whole data folder, .htaccess included; "
        "then run `web-search-helper check-online <url> --lang …`."
    )


@main.command()
@click.argument("site", type=click.Path(exists=True))
@click.option("--port", default=8765, show_default=True)
def serve(site, port):
    """Serve SITE with `php -S`, as the hosting would."""
    from .site import serve as run

    proc = run(site, port)
    click.echo(f"http://127.0.0.1:{port}/  (Ctrl-C to stop)")
    try:
        proc.wait()
    except KeyboardInterrupt:
        proc.terminate()


@main.command()
@click.argument("index", type=click.Path(exists=True))
@click.option("--runs", default=5, show_default=True)
@click.option("--question", default="test question", show_default=True)
@click.option("--budget-ms", default=150.0, show_default=True, help="Fail above this median search time.")
def bench(index, runs, question, budget_ms):
    """Time the PHP engine on INDEX (needs php on PATH)."""
    from .site import bench as run

    r = run(index, runs, question)
    click.echo(json.dumps(r, indent=2))
    if r.get("slowing_extensions"):
        logger.warning(
            f"warning: {', '.join(r['slowing_extensions'])} loaded; it slows PHP loops several "
            "times over and is rarely on a production server. Measure there too "
            "(check-online reports the endpoint's time)."
        )
    if r["search_ms_median"] > budget_ms:
        logger.error(
            f"median {r['search_ms_median']:.0f} ms is over the {budget_ms:g} ms budget: "
            "time to consider an approximate index (see ann-router)."
        )
        sys.exit(1)


@main.command("check-online")
@click.argument("base_url")
@click.option("--lang", "langs", multiple=True, required=True)
@click.option("--question", default="test")
@click.option("--data-dir", default="search-data", show_default=True)
def check_online(base_url, langs, question, data_dir):
    """After uploading: is the corpus private, and does search.php answer?"""
    from .site import check_online as run

    r = run(base_url, list(langs), question, data_dir)
    click.echo(json.dumps(r, ensure_ascii=False, indent=2))
    sys.exit(0 if r["ok"] else 1)


if __name__ == "__main__":
    main()
