"""Pull-request check (SPEC §10): run the DocDrift CLI on a PR's diff against each relevant docs file.

Decides which docs files to analyze, runs `main.py --format json` once per file, and writes the PR
comment (only findings that passed the guardrails). No analysis or validation happens here.

Usage:
  python3 integration/pr_check.py --diff pr.diff --docs README.md "docs/**/*.md" --out comment.md
"""

import argparse
import builtins
import glob
import json
import keyword
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from docdrift.diff_parser import read_diff  # noqa: E402
from docdrift.errors import InputError  # noqa: E402
from docdrift.sections import read_sections  # noqa: E402

MARKER = "<!-- docdrift -->"
IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
IGNORED_NAMES = set(keyword.kwlist) | set(dir(builtins)) | {"self", "cls"}


# --- Which docs files to analyze ----------------------------------------------

def changed_names(diff) -> set[str]:
    """Identifiers (4+ chars, not keywords/builtins) on changed lines, plus changed file stems."""
    names = {Path(f.path).stem for f in diff.files}
    for f in diff.files:
        for h in f.hunks:
            for line in h.added + h.removed:
                names.update(n for n in IDENT_RE.findall(line) if len(n) >= 4 and n not in IGNORED_NAMES)
    return names


def select_docs(paths: list[str], names: set[str], read=lambda p: Path(p).read_text(encoding="utf-8")):
    """Split docs files into (analyze, skipped). README always; CHANGELOG never; others if they mention a name."""
    analyze, skipped = [], []
    for p in paths:
        base = Path(p).name.lower()
        if base.startswith("changelog"):
            skipped.append((p, "changelog"))
        elif base == "readme.md":
            analyze.append(p)
        elif any(re.search(rf"\b{re.escape(n)}\b", read(p)) for n in names):
            analyze.append(p)
        else:
            skipped.append((p, "mentions nothing from the changed code"))
    return analyze, skipped


def expand(patterns: list[str]) -> list[str]:
    """Expand globs relative to the current directory, keeping order and dropping duplicates."""
    out = []
    for pat in patterns:
        for p in sorted(glob.glob(pat, recursive=True)) or []:
            if Path(p).is_file() and p not in out:
                out.append(p)
    return out


# --- PR comment -----------------------------------------------------------------

def safe(text: str) -> str:
    """One line, and no @mentions (a zero-width space after @ stops GitHub notifying anyone)."""
    return " ".join((text or "").split()).replace("@", "@​")


def quote(text: str) -> str:
    """Docs text for the comment, without a leading list marker (it would nest a second bullet)."""
    return re.sub(r"^[-*+]\s+", "", safe(text))


def render_comment(results: list[dict], model: str, is_mock: bool) -> str | None:
    """Markdown comment from per-file JSON reports. None when there is nothing verified to say.

    Shows stale findings that passed every guardrail, and unsure findings whose evidence checked out
    (status not_applicable: they carry no fix to validate). Rejected findings never appear.
    """
    stale, review = [], []
    for r in results:
        for f in r["report"]["findings"]:
            where = f"`{r['docs']}` → {r['headings'].get(f['section_id']) or f['section_id']}"
            if f["verdict"] == "stale" and f["validation_status"] == "passed":
                stale.append((where, f))
            elif f["verdict"] == "unsure" and f["validation_status"] == "not_applicable":
                review.append((where, f))
    if not stale and not review:
        return None

    n = len(stale)
    title = f"{n} documentation section{'s' if n != 1 else ''} may be outdated" if n else "Documentation worth a look"
    out = [MARKER, f"### 📄 DocDrift: {title}", ""]
    if is_mock:
        out += ["**[MOCK MODEL OUTPUT]** Findings come from a fixture file, not a real model.", ""]
    for where, f in stale:
        out += [f"**{where}**", "",
                f"- **Docs say:** {quote(f['doc_evidence'])}",
                f"- **This PR:** `{safe(f['diff_evidence'])}`",
                f"- **Why:** {safe(f['reason'])}"]
        if f.get("suggested_text"):
            out += [f"- **Suggested fix:** {quote(f['suggested_text'])}"]
        out.append("")
    if review:
        out += ["**Worth a look** (the model wasn't sure):", ""]
        out += [f"- {where}: {safe(f['reason'])}" for where, f in review]
        out.append("")
    out.append(f"<sub>Suggestions only; nothing was changed. Model: `{model}`. Review before applying.</sub>")
    return "\n".join(out) + "\n"


# --- Main -----------------------------------------------------------------------

def run_docdrift(diff_path: str, docs_path: str, extra: list[str]) -> tuple[int, dict | None, str]:
    cmd = [sys.executable, str(ROOT / "main.py"), "--diff", diff_path, "--docs", docs_path, "--format", "json"]
    r = subprocess.run(cmd + extra, capture_output=True, text=True)
    return r.returncode, (json.loads(r.stdout) if r.returncode == 0 else None), r.stderr.strip()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="DocDrift pull-request check.")
    p.add_argument("--diff", required=True)
    p.add_argument("--docs", nargs="+", default=["README.md", "docs/**/*.md"])
    p.add_argument("--out", required=True, help="where to write the PR comment (not written if nothing found)")
    p.add_argument("--model", default="qwen3:4b")
    p.add_argument("--backend", choices=["ollama", "mock"], default="ollama")
    p.add_argument("--mock-response")
    args = p.parse_args(argv)

    try:
        diff = read_diff(args.diff)  # invalid diff: stop before any model call
    except InputError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if not diff.files:
        print("No .py files changed; nothing to check.")
        return 0

    analyze, skipped = select_docs(expand(args.docs), changed_names(diff))
    for path, why in skipped:
        print(f"skip {path}: {why}")
    extra = ["--backend", "mock", "--mock-response", args.mock_response] if args.backend == "mock" else ["--model", args.model]

    results = []
    for docs in analyze:
        print(f"check {docs} ...", flush=True)
        code, report, err = run_docdrift(args.diff, docs, extra)
        if code != 0 or report is None:
            print(f"error on {docs} (exit {code}): {err}", file=sys.stderr)
            if code == 3:
                return 3  # backend down: fail the check visibly
            continue  # unreadable docs file: skip it, keep checking the others
        for f in report["findings"]:
            if f["validation_status"] == "rejected":
                print(f"  rejected {f.get('section_id')}: {f.get('rejection_reason', '')}")
        results.append({"docs": docs, "report": report,
                        "headings": {s.id: s.heading for s in read_sections(docs)}})

    comment = render_comment(results, args.model if args.backend != "mock" else "mock", args.backend == "mock")
    if comment:
        Path(args.out).write_text(comment, encoding="utf-8")
        print(f"Wrote PR comment to {args.out}")
    else:
        print("No verified findings; no comment.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
