---
title: DocDrift
emoji: 📄
colorFrom: indigo
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
---

# DocDrift

[![Tests](https://github.com/Pranavvr/docdrift/actions/workflows/tests.yml/badge.svg)](https://github.com/Pranavvr/docdrift/actions/workflows/tests.yml)

**Flags documentation that a pull request just made wrong.** When a PR changes Python code, DocDrift reads the diff and your docs. If a section now contradicts the code, it comments on the PR with the evidence and a suggested fix. It runs on your own GitHub runner with a local model: no API key, and your code never leaves GitHub.

**See it live:** [this pull request](https://github.com/Pranavvr/docdrift-demo/pull/1) raises a retry count from 3 to 5. DocDrift commented:

> **📄 DocDrift: 2 documentation sections may be outdated**
>
> **`README.md` → Retries**
> - **Docs say:** The client retries 3 times, waiting 2 seconds between attempts.
> - **This PR:** `+MAX_RETRIES = 5`
> - **Suggested fix:** The client retries 5 times, waiting 2 seconds between attempts.
>
> *(and the same for `docs/configuration.md`)*

## Add it to your repository

1. Create `.github/workflows/docdrift.yml` in your repository with the workflow below (also in [`integration/example-workflow.yml`](integration/example-workflow.yml)).
2. Commit it to your default branch. The first run downloads the model (about 2.5 GB) and caches it for later pull requests.
3. Open a pull request that changes Python code. If any docs now contradict it, DocDrift comments on the PR. If nothing is affected, it stays quiet.

```yaml
name: DocDrift
on:
  pull_request:
  push:
    branches: [main]   # your default branch; keeps the model cached for PRs
permissions:
  contents: read
  pull-requests: write
jobs:
  docdrift:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0   # needed to diff the PR against its base
      - uses: Pranavvr/docdrift@v1
        # with:
        #   docs: "README.md docs/**/*.md"   # files or globs to check
        #   model: qwen3:4b
```

Good to know:
- Only changes to `.py` files are checked. Pull requests that change no Python code are skipped without running the model.
- A run takes a few minutes per docs file on GitHub's standard runners. On private repositories that counts toward your Actions minutes.
- Pull requests from forks get no comment, because GitHub gives them a read-only token.
- If your organization restricts third-party actions, an admin needs to allow `Pranavvr/docdrift`.

More detail in [GitHub pull-request check](#github-pull-request-check) below.

## How it works, in short

At its core DocDrift is a command-line tool: it takes a code diff and a README, flags README sections the change may have made inaccurate, shows the evidence, and suggests targeted fixes for a human to review. The pull-request check runs this same tool.

**Design principle:** the LLM interprets what a change *means*; Python decides what the LLM is allowed to conclude. Every model finding passes through six guardrails (G1–G6) that check its evidence against the real inputs before anything is shown as an accepted fix. The tool never modifies input files.

Full requirements: [`SPEC.md`](SPEC.md) (v1.7; changes from v1.2 are noted at the top with reasons).

## Try the CLI in the browser

**[Hugging Face Space](https://huggingface.co/spaces/pranavraghavrao/docdrift)**. It runs this same CLI behind a small web page in `demo_app/` and shows its report. Pick a sample case or paste your own diff and README.

- Real-model runs use qwen3:4b on Hugging Face's free CPU and take about 2 minutes (TC-01: 106 s). Locally on an Apple M2 they take 20–45 s.
- The model downloads when the Space starts, so for 1–2 minutes after a restart the page shows it as loading. Mock runs work right away.
- Mock runs (TC-01, TC-03, TC-05) and invalid input (TC-04) return instantly.
- The page uses Streamlit. That dependency is for the hosted demo only; `docdrift/` and `main.py` still use the standard library only. The `Dockerfile` and the block at the top of this file configure the Space.

## Setup

Requirements:
- **Python 3.10+**. No runtime dependencies (standard library only).
- **pytest**, only to run the tests.
- **[Ollama](https://ollama.com/download)**, only for real-model runs. The mock backend needs nothing.

```bash
git clone https://github.com/Pranavvr/docdrift.git
cd docdrift
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# For real-model runs:
ollama serve              # if Ollama isn't already running
ollama pull qwen3:4b      # default model (~2.5 GB)
ollama pull gemma3:4b     # optional, for comparison
```

## Run

No Ollama? `./demo.sh` still runs: it falls back to the labelled mock backend, and `pytest` needs no model. On Windows, use WSL, or run the three commands from `demo.sh` directly.

```bash
./demo.sh                 # representative case, guardrail rejection, invalid input (~30 s)

python3 -m pytest -q      # 76 deterministic tests, no model needed

# Real model (default qwen3:4b)
python3 main.py --diff samples/tc01/change.diff --docs samples/tc01/README.md

# Mock model (labeled [MOCK MODEL OUTPUT]; no Ollama needed)
python3 main.py --diff samples/tc01/change.diff --docs samples/tc01/README.md \
  --backend mock --mock-response tests/fixtures/tc01_stale.json

# On your own code
git diff > change.diff
python3 main.py --diff change.diff --docs README.md
```

| Option | Values | Default |
|---|---|---|
| `--format` | `markdown`, `json` | `markdown` |
| `--backend` | `ollama`, `mock` | `ollama` |
| `--model` | any pulled Ollama model | `qwen3:4b` |
| `--mock-response` | fixture JSON (mock only) | — |
| `--max-context` | largest context window to request (tokens) | `32768` |

Exit codes: `0` report produced · `1` invalid input file (model not called) · `2` bad command-line usage · `3` model backend unavailable or unusable output.

## GitHub pull-request check

DocDrift can run on every pull request and comment when the change may have made the docs outdated. Setup is one workflow file: see [Add it to your repository](#add-it-to-your-repository).

**See it on real pull requests** in [`docdrift-demo`](https://github.com/Pranavvr/docdrift-demo/pulls), a small HTTP client:
- [PR #1](https://github.com/Pranavvr/docdrift-demo/pull/1) raises the retry count from 3 to 5. DocDrift flags the README and `docs/configuration.md`, which still say 3, and suggests the fix for each.
- [PR #2](https://github.com/Pranavvr/docdrift-demo/pull/2) adds an optional `headers` argument. The docs don't mention it but aren't wrong. An earlier version flagged it anyway; that false alarm became test case TC-08 and guardrail G6, and the comment now reads "no documentation affected now".
- [PR #3](https://github.com/Pranavvr/docdrift-demo/pull/3) only edits docs. No `.py` file changed, so the model isn't run.

What it does on each PR:
- Skips the PR if no `.py` files changed (no model is set up).
- Checks `README.md` always, and a `docs/` page only if it mentions a name from the changed code. `CHANGELOG*` files are never checked, because they describe the past on purpose.
- Runs the same CLI once per docs file, on the GitHub runner with a local Ollama model (no API key).
- Posts **one** comment listing docs that contradict the change (findings that passed the guardrails), and updates it on later pushes. Rejected and `unsure` findings go to the Actions log, not the comment. If nothing is affected, it stays quiet.
- Never edits or commits anything.

Limits: a run takes a few minutes (the model is cached between runs; the `push` trigger keeps that cache available to PRs), and pull requests from forks can't get comments because GitHub gives them a read-only token. See [SPEC §10](SPEC.md).

## How it works

```
change.diff ─► diff_parser ─┐
                            ├─► prompt ─► ONE model call ─► guardrails G1–G6 ─► report
README.md ──► sections ─────┘   (schema-forced JSON,           (Python only)
              (token budget)     retry once on bad output)
```

| Guardrail | Rejects a finding when… |
|---|---|
| **G1** Section scope | it names a section that wasn't sent to the model |
| **G2** Verifiable evidence | its quoted diff line or README text doesn't exist (after normalizing whitespace and quotes) |
| **G3** Fixed verdicts | its verdict isn't `stale` / `still_accurate` / `unsure`; `unsure` never carries a fix |
| **G4** Contained edits | the quoted README text isn't unique in its section, or the fix is identical to it |
| **G5** No unsupported values | the fix introduces a number or identifier that isn't in the original text or an added diff line |
| **G6** Optional additions | it says "stale", but the diff only adds parameters with defaults (every existing call behaves as before), or its fix only adds a new optional parameter to the docs (incomplete, not wrong) |

Passing the guardrails confirms the evidence exists, not that the fix is right. A human makes the final call.

## Sample data and expected outputs

Each case is in `samples/tcNN/` (`change.diff` + `README.md`). Mock fixtures are in `tests/fixtures/`.

| Case | Input | Expected |
|---|---|---|
| TC-01 | `get_setting` now returns `None`; README says it raises `KeyError` | `stale`, passing fix |
| TC-02 | `greet` gains an optional parameter; README still valid | `still_accurate`, no fix |
| TC-03 | retries 3 → 5; mock suggests "10 retries" | fix rejected by G5 *(automated test)* |
| TC-04 | not a diff | error, exit 1, model not called *(automated test)* |
| TC-05 | mock cites section `s9`, which wasn't sent | rejected by G1 *(automated test)* |
| TC-06 | log-level default changes; env var may override it | `unsure`, no accepted fix |
| TC-07 | `timeout=None` → `30`; README says "requests wait as long as the server takes" (never says "timeout") | `stale`, fix passes G5 |
| TC-08 | `get(url)` gains an optional `headers` argument (from a real PR-check run) | `still_accurate`, no fix |

Example (TC-01, abbreviated):

```
## Stale findings
### `s3` (Error handling)
- Diff evidence: `+ return None`
- Doc evidence: "`get_setting(name)` raises `KeyError` if the setting does not exist."
- Suggested fix (guardrails passed; review before applying):
  > `get_setting(name)` returns `None` if the setting does not exist.
```

## Evaluation results (real models)

TC-01, 02, 06, 07 and 08 were run 3× on each model by the [Eval workflow](.github/workflows/eval.yml) on a standard GitHub Actions runner (4 CPUs, no GPU), with SPEC v1.7. Anyone can rerun it from the Actions tab. Every raw report is in `eval/results/`, and the per-run table is in [`eval/results/summary.md`](eval/results/summary.md).

Each run is graded twice: is the **model's verdict** right (before guardrails), and is the **tool's outcome** right (what the user sees after guardrails)?

| Case | qwen3:4b model / tool | gemma3:4b model / tool |
|---|---|---|
| TC-01 stale | 3/3 · 3/3 | 3/3 · 0/3 |
| TC-02 still accurate | 0/3 · 3/3 | 0/3 · 3/3 |
| TC-06 unsure | 0/3 · 0/3 | 0/3 · 0/3 |
| TC-07 stale, no name match | 3/3 · 3/3 | 3/3 · 0/3 |
| TC-08 still accurate (real PR) | 1/3 · 3/3 | 3/3 · 3/3 |
| **Total** | **7/15 · 12/15** | **9/15 · 6/15** |

What this shows:
- **qwen3:4b is the better choice,** and that's why it's the default. Its verdicts are slightly less often right than gemma3's, but its evidence and fixes check out, so what users see is right 12 times out of 15. Runs take 20–40 s.
- **The guardrails turn a wrong model into a right tool.** On TC-02 and TC-08 qwen3 called correct docs "stale" in 5 of 6 runs; G6 rejected every one, so no false alarm reached the user. gemma3 often reaches the right verdict but quotes the README as if it were the diff, or suggests a "fix" identical to the original; G2 and G4 reject those. A weak model ends up unhelpful rather than misleading.
- **Main weakness: overconfidence on ambiguous changes (TC-06).** Both models confidently say the docs should read "logs at `WARNING`". The evidence is real and `WARNING` is in the diff, so every guardrail passes, but an environment variable may override the default. Guardrails check evidence, not judgement.

Model notes: `qwen3:8b` (the original default) was replaced by `qwen3:4b` because an 8B model doesn't run reliably in 8 GB RAM, and a 4B model keeps the comparison with `gemma3:4b` like for like. qwen3's hidden "thinking" step made runs take about 5 minutes, so it's turned off for models that report the capability. On an Apple M2 with 8 GB RAM, qwen3:4b runs take 20–45 s, about the same as on the GitHub runner.

## Implemented, mocked, deferred

**Implemented:** everything in SPEC v1.7. That covers diff validation, README sectioning, token-budget section selection with explicit context size, one model call with schema-forced JSON and one retry, guardrails G1–G6, Markdown/JSON reports, exit codes, the GitHub pull-request check, 76 tests run in CI on every push, and the evaluation runner.

**Mocked:** the model, in automated tests and as a demo fallback (`--backend mock`). Mock output is always labeled `[MOCK MODEL OUTPUT]`. All sample diffs and READMEs are **synthetic**.

**Deferred:**
- TC-06 prompt improvement (see next steps)
- READMEs too large for one call (would need several calls; the spec requires one call per run)
- Languages other than Python, writing fixes back to files, git hooks, comments on pull requests from forks

## Limitations

- **Guardrails verify evidence, not meaning.** A fix can pass every check and still be wrong (TC-06).
- **Token counts are estimated** (characters ÷ 3), not measured with the model's tokenizer. Only READMEs too large for one call fall back to keyword ranking, which can miss sections that describe behavior in different words. Those are listed as "not analyzed", not skipped silently.
- **G6 is deliberately narrow.** It recognizes two exact patterns: a diff that does nothing but add parameters with defaults, and a fix that only inserts a new optional parameter into the docs. A fix worded differently ("You can also pass `headers`") gets through. It also can't tell when docs list a function's exact parameters ("takes exactly one argument"); there, a correct "stale" would be rejected.
- **G5 only sees explicit values.** It doesn't catch "five" vs. "5". A correct fix can fail if the diff implies a value without stating it (e.g. `.get()` returning `None` implicitly).
- **Small local models are slow and inconsistent:** 20–80 s per run on 8 GB RAM, with variable results between runs.
- Evaluated on 8 cases: 7 hand-made, 1 from a real PR-check run. Not yet on real-world commits.

## Next steps

1. **Overconfidence (TC-06):** prompt the model to look for overrides (env vars, config files, call-site arguments) before saying "stale". Or add a Python check that downgrades a stale finding to `unsure` when the diff shows an `os.environ`/config lookup next to the changed value.
2. **Real-world evaluation:** run on commits from open-source projects where the README was later fixed, to measure misses as well as false alarms.
3. **G5 robustness:** reject malformed suggestions (e.g. unbalanced backticks) with a clear reason.
4. **Large docs:** split across several calls, or retrieve sections by meaning rather than keywords.
