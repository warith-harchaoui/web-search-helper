# Changelog

## [Unreleased]

### Changed

- **mypy runs clean on `src/web_search_helper`.** The pre-push gate and CI run it, with no change of behaviour.

## [0.7.0] - 2026-12-31

### Changed

- **os-helper 5.2.0 is the new minimum.** A corpus folder is walked with `osh.recursive_glob(include_hidden=True)`, its files read in the same path order as before, dot files included. `check-online` and the LLM judge call `osh.http_request`. `serve` starts and stops `php -S` with `osh.start_process` and `osh.stop_process`, so Ctrl-C now kills a server that ignores the polite stop after 30 seconds. `bench` runs PHP under `osh.system`.
- **The Windows console fix comes from os-helper** (`console_never_refuses_a_character()`), in place of the same three lines kept here.

## [0.6.0] - 2026-12-29

### Changed (breaking)

- **The JSON commands print one envelope, `{"ok", "data", "error"}`.** `search`, `calibrate`, `suggest`, `bench` and `check-online` move their answer or report under `data`. A failure sets `ok` to false and puts the exception type and its message in `error`. Read `.data.sure` where a script read `.sure`.

### Changed

- **Dependencies keep a floor only.** No requirement has an upper bound any more (`os-helper>=4.3.0` instead of `os-helper>=4.3.0,<5`). A cap published on PyPI stays frozen there, so each major of a sibling forced a release of this package before the two would install together.
- **The JSON envelope comes from os-helper.** The command line builds on `os_helper.envelope` from os-helper 4.4.0, which replaces this package's own copy. What it prints stays the same.
- **The MCP (Model Context Protocol) surface runs on FastMCP.** Installing the `[mcp]` extra now pulls `fastmcp` in place of `fastapi-mcp` and its `mcp<2` cap, which clashed with every package needing version 2 of the `mcp` library. Python 3.11 and later get fastmcp 4, built on `mcp` 2.x, while Python 3.10 gets fastmcp 3, which stays on `mcp` 1.x. Every HTTP route is published as a tool at the same `/mcp` path, as before.
- **`search` encodes the question itself.** The README calls `wsh.search(idx, q)` with no vector, which silently ran the words-only engine. Each caller rebuilt the embedder from `idx.meta["model"]` to get the meaning half. Without `qv`, `search` now encodes the question with the model the index records, built once and kept. `words_only=True` opts out. When that model needs the `[embed]` extra and the extra is missing, the search runs on words and logs one warning with the command `pip install 'web-search-helper[embed]'`. `POST /query` keeps the protocol of `search.php`, where a request with no vector searches by words. The calls written for the old signature still work. A test runs the Python block of the README and of LISEZMOI: it fails on the old code.

### Fixed

- **A failure from outside the code reads as one line.** A malformed corpus made `build` print the internals of `json.decoder` and exit 0. A bad file, an unreachable host or a missing extra now ends on a single line on stderr that names the exception type and its message, with exit code 1. Ctrl-C exits 130. Any other exception is a bug of this package and keeps its traceback, so that the bug gets reported.
- **`build` prints its advice on stderr.** The ann-router notice followed the summary line on stdout. `build … | tail -1` read the advice in place of the index written. stdout now carries the summary line alone.
- **A corpus folder reads its `.jsonl` files.** The README and `read_corpus` promised a folder of them, yet a folder holding only JSONL came back as an empty corpus.
- **`web-search-helper build` without the `[embed]` extra says what to install.** One line names `pip install 'web-search-helper[embed]'`, or `--model hash` for a dry run without weights, instead of a traceback.
- **The quick start runs in an empty folder.** It writes a sample corpus of five passages with its three question files (inside, outside, suggested). The `build/en.php` it never built is gone. A `URL` variable replaces example.org.
- **`web-search-helper-api` and `web-search-helper-mcp` without their extra print one line.** A missing extra ended in a traceback that buried the install command. Each command, `--help` included, now prints that command (`pip install 'web-search-helper[api]'`, `[mcp]` for the second) on one line and exits 1. A library import of the module raises `ImportError` as before.

## [0.5.0] - 2026-12-07

### Added

- `meta.aside`: a passage marked `{"meta": {"aside": true}}` (a figure's alt text, a note) never opens a composed answer while a prose sentence can, and comes after the prose when both are kept. On the blog posts, answers opened on "Figure: Screenshot of the qr4prez form…" when the alt text outscored the paragraph about the form.
- A fourth route in the verdict, the mixed one: the best window's cosine plus 0.2 × log(1 + BM25), plus 0.05 when every word was found in one passage, against `mix_min`. A question with some meaning and some words, and not enough of either for its own route, is answered. `calibrate` searches `mix_min` last and keeps it only where it lowers the cost; indexes without it behave as before. On 24 blog posts (344 questions the posts answer, 480 they do not), wrongly refused questions went from 75 to 45 and wrongly answered ones from 12 to 14; the weights were chosen with each post left out in turn. A better-trained model, multilingual-e5-small, was measured first and did worse (75 and 21).
- `suggest INDEX QUESTIONS --write`: the questions a page offers are written into the index (`meta["suggested"]`: text, vector, best passage), and both twins answer them, that passage first, when they come back word for word (the first call, which has no vector, included) or within `sug_min` (default 0.9) of a suggestion's vector. The report says whether the rule alone would have answered and which section now does. On 24 blog posts, 28 of the 72 suggested questions were refused before; none now. The closest outside question stood at 0.84 from a suggestion, the in-corpus rewordings at 0.91 to 0.96. The answer then says `suggested`, and `composeAnswer(..., { oneSection: true })` takes its sentences from the section of the first hit, the passage measured for the suggestion, instead of the section of the best-scoring sentence.
- `composeAnswer(result, { oneSection: true })` takes every sentence from the section of the best one: a paragraph rather than a collage of sections, and a single source to send the reader to.

### Changed

- `calibrate`: when the inside and outside questions overlap, `lex_min`, `sem_min` and `sec_min` are no longer left at their previous values. They are searched together for the fewest questions on the wrong side, a wrongly answered outside question counting double, ties going to the stricter thresholds; `report["search"]` gives the cost before and after. On 24 blog posts with near-topic outside questions, the defaults refused about half of the inside questions.
- French answers keep their space before `;` `:` `!` `?` instead of losing it (`fines : 215`, not `fines: 215`): a no-break space before the colon, a narrow one before the others, as French typography wants (a narrow space before a colon looked like none in most fonts). English ones still have none.

### Fixed

- **`--help` survives a redirected Windows console.** Redirected on Windows (`--help > help.txt`, a CI log), stdout takes the cp1252 code page, which has neither ⭐️ nor →, so the last line of the help killed the command with a `UnicodeEncodeError`. stdout and stderr now print `?` for a character the code page lacks; a test replays the `--help` of each console script on a cp1252 stream.

## [0.4.0] - 2026-11-23

### Added

- Unacceptable questions are refused before any search, in two layers. The screen, always on and carried by the index (`meta["moderation"]`, from `assets/moderation.json`), lists words and phrases abusive in every context, never subjects. The LLM judge runs on the server when `search-data/judge.php` configures an OpenAI-compatible endpoint (verdicts cached a day under a salted hash, after the quota; `fail` open or closed), in the Python door through `WSH_JUDGE_*`, and in the browser, where the writer's model judges the question before writing (`Writer.judge`). The answer is `{"sure": false, "refused": "moderation" | "judge", "terms": []}`; `WebSearch.ask` stops there and `mount` says why. `moderation.py` is the Python twin; `tests/test_moderation.py` runs the screen and a fake judge through both twins. Indexes built before this version carry no screen: rebuild them.
- Rules, a rudimentary judge in pure PHP: `moderation.json` lists, per language, a target and a stance that refuse a question together (prejudice, sexual request, weapon or drug how-to, harassment how-to, genocide denial, Nazi praise, wished harm), with a critical framing as the way out. They are compiled at build time into expressions read alike by Python's `re` and PCRE, carried by the index, and run by `screen` in both twins. 40/40 on the labelled questions, 50/50 on fresh ones, none of the 55,000 sentences of a book corpus refused.

- Every command line ends its `--help` on one line, after a blank one: `⭐️ on GitHub: https://github.com/warith-harchaoui/web-search-helper`. A test checks it for each console script. README.md and LISEZMOI.md carry one invitation to star the repository, right after the paragraph that says what the tool does.

### Changed

- Every module that logs declares `logger = logging.getLogger(__name__)` at the top and logs through it instead of `osh.info(...)`, so each record carries the module's dotted name rather than `os_helper`, and a CLI that configures its own package logger now sees them. Logging is still configured only in the entry point.
- CODING.md and CONTRIBUTING.md state the logging rule (a module logger, configuration only in the entry point) and the modern typing syntax (`list[dict]`, `str | None`).
- ruff names its rules instead of relying on its default set, and selects UP006/UP007/UP035/UP045 (modern typing syntax).

## [0.3.0] — 2026-11-16

The repository follows the suite's reference member (audio-helper) file for
file. Nothing changes in the search itself: `search.php`, `engine.py` and
`web-search.js` answer exactly as in 0.2.0.

- CI renamed `ci.yml` (badges follow): ruff pinned to 0.15.21, tests on
  Python 3.10 and 3.13, PHP checked before the parity test.
- Depends on `os-helper>=4.2,<5`, like every member: directories, copies,
  existence checks and the bench's temporary PHP file go through it, and so
  do the logs (`osh.info`, `osh.warning`, `osh.error`). The bench's warnings
  still reach stderr by default; the new info lines stay silent unless
  `osh.verbosity(1)` asks for them.
- `requirements.txt` (the core dependencies, mirrored from `pyproject.toml`
  and checked by `tests/test_requirements_mirror_pyproject.py`),
  `requirements-dev.txt`, `environment.yaml`, and in `assets/` the Poetry
  helpers `requirements_to_toml.py` and `manual_poetry.sh`.
- `CODING.md` (the suite's coding standard) and `CONTRIBUTING.md`, which
  states the parity rule: a change to ranking, verdict, excerpts or tokenizer
  lands in `engine.py` and `search.php` in the same commit.
- Fix: `web-search-helper-api --help` and `web-search-helper-mcp --help`
  started a server and never returned. Both are click commands now, with
  `--host` and `--port` (also `WSH_HOST`, `WSH_PORT`; `PORT` still works);
  `tests/test_every_command_answers_help.py` runs every console script with
  `--help` under a timeout.
- Fix: `/gui` never offered the written answer, because the API did not
  serve the `writer-plan.json` that `web-search.js` fetches next to itself.
  It does now, and the API gains `GET /health` (not an MCP tool).
- `Dockerfile` and `docker-compose.yml`: the HTTP API on port 8040, indexes
  mounted read-only from `./search-data` (`WSH_DATA_DIR`), a healthcheck on
  `/health`; build-args `WITH_EMBED=1` and `WITH_MCP=1` add those extras.
- `scripts/check_triggers.py`, run by `tests/test_skill.py`: every capability
  must be named in the skill's description, under the 1024-character cap,
  with a SKIP clause, and `TRIGGERS.md` must mirror the skill's copy. It found
  two capabilities the description left out, the written answer in the
  browser and the leak check after upload; both are named now, and in the
  trigger catalogue. `skills/README.md` (installing the skill) and
  `references/surfaces.md` (library, website files, HTTP API, MCP, `/gui`).
- Two more guards from audio-helper: `tests/test_doc_commands.py` parses every
  `web-search-helper <sub>` line in the fenced blocks of the READMEs, the
  examples, `GUI.md`, `CONTRIBUTING.md` and the skill against the click
  definitions (40 lines, all valid); `tests/test_readme_install_pin.py`
  refuses a Markdown file that pins this package to a git tag instead of
  `pip install web-search-helper`.
- `GUI.md`: the `/gui` page, what it shows (two-pass search, excerpts or
  refusal, extractive answer, written answer when the machine can bear it)
  and what it deliberately leaves out.
- `assets/diagrams/how-it-works` and `comment-ca-marche` (SVG, PNG): your
  machine indexes, the PHP server searches and judges, the visitor's browser
  embeds the question and composes the answer. Shown under "How it works" /
  "Comment ça marche", next to a new "The Promise" / "La promesse": what is
  guaranteed private, what travels (model weights), what remains possible
  (patient scraping).

## [0.2.0] — 2026-11-15

First release on PyPI.

- A pre-push gate (ruff, then the full test suite on the commit being
  pushed), a test that refuses any machine path or hard-coded absolute path
  in tracked files, and CI actions off Node 20, as across the suite.

- The bandwidth probe measures the line the way the model will load: one
  Range request per weight shard, all at once, timed from the first byte.
  On livre-elephant the old probe (one shard, whole request) said 5.4 MB/s
  where the model's 3.1 GB came down at 18 MB/s, and withheld the writer
  from a line that could take it; the new one reads 11 to 23 MB/s there.
  `measureBandwidth` takes one URL or several.
- Excerpts never cut a TeX formula. A window bound inside `$$…$$`, `\[…\]`
  or `\(…\)` moves out of it, in search.php and engine.py alike. Found on a
  book whose display formulas run past the 400 characters that sentence
  snapping looks ahead: 8 excerpts out of 486 ended half way through one,
  which KaTeX then printed raw.
- `from_vectors` and `vectors_from_int8`: build an index from embeddings a
  site already computes, without re-embedding (and with the same vectors, to
  compare engines). Window ends may repeat: an empty window left by another
  pipeline keeps its vector aligned.
- Optional written answer in the visitor's browser: `Writer`, `chooseRung`,
  `probeDevice`, `measureBandwidth`, `checkGrounding`, and a button in
  `mount(..., { writer: true })`. The model comes from `writer-plan.json`,
  best-engine-ai-helper's ladder for the `rag-answer` usage (Gemma 4 E4B
  then E2B, q4f16 or q4, ranked by scores measured on the task; LFM2 1.2B
  measured and left out), chosen at run time from WebGPU,
  shader-f16, device memory, storage, mobile, data saver, the cache and the
  bandwidth measured on the model's own files. `chooseRung` is checked
  against best-engine's `browser.choose` on 2 251 simulated devices. A
  written answer whose sentences the cited excerpts do not support is set
  aside. `install` copies the plan.
- `scripts/eval_writer.py` measures each rung on a corpus's own questions in
  Chrome on WebGPU (an answer counts when grounded and in the question's
  language); `scripts/make_writer_plan.py` regenerates the plan and the
  parity fixture from best-engine-ai-helper.
- Joins the AI Helpers suite: agent skill (`skills/web-search-helper/`),
  `CITATION.cff`, CI running the PHP parity test on every push.
- English tested like French: parity test over both languages; on the
  book this tool was extracted from, 15/15 English and 19/19 French guard
  questions fall on the right side (answer or refusal).
- Bilingual demo page (`?lang=fr` / `?lang=en`).
- Default `sec_min` 0.561, the value measured on that book.
- `bench` warns when pcov or xdebug distorts the timing.
- `install` accepts an index built straight into the site folder; `--demo`
  copies the bilingual demo page, now a package asset.
- HTTP API (`web-search-helper-api`, `[api]`) with a `/gui` page, and MCP
  server (`web-search-helper-mcp`, `[mcp]`), as across the suite.
- `TRIGGERS.md`, mirrored into the skill and checked by a test.
- Fix: the hash test embedder records its parameters in the index, so an
  index built at 32 dimensions is queried at 32.

## [0.1.0] — 2026-11-12

First version, extracted from the search engine of a book's companion
website.

- `build`: JSONL, Markdown or text corpus → one index file per language, a PHP
  script that answers 404 when requested by URL.
- `search.php`: BM25 with conjunctive pass and typo tolerance, best-window and
  section cosines, reciprocal rank fusion, "I cannot answer" verdict, excerpts
  of at most two windows, quota per address.
- `web-search.js` (+ `.d.ts`): question embedding with transformers.js,
  two-step query (words, then meaning), extractive answer composition, minimal
  widget.
- `calibrate`: thresholds measured halfway between questions the corpus answers
  and questions it does not.
- `bench`, `serve`, `install`, `check-online`.
- `engine.py`, the Python twin of `search.php`, checked against it by
  `tests/test_php_parity.py`.
