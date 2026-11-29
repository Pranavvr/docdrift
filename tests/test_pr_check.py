"""Pull-request check (SPEC §10): docs selection, comment content, end-to-end with the mock backend."""

import shutil
from pathlib import Path

from docdrift.diff_parser import read_diff
from integration import pr_check

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
FIX = ROOT / "tests" / "fixtures"


def test_changed_names_uses_changed_lines_and_file_stems():
    names = pr_check.changed_names(read_diff(str(SAMPLES / "tc03" / "change.diff")))
    assert "MAX_RETRIES" in names and "client" in names
    assert "import" not in names and "None" not in names  # keywords and builtins dropped


def test_select_docs_always_readme_never_changelog():
    docs = {"README.md": "nothing relevant", "CHANGELOG.md": "MAX_RETRIES was 3"}
    analyze, skipped = pr_check.select_docs(list(docs), {"MAX_RETRIES"}, read=docs.get)
    assert analyze == ["README.md"]
    assert skipped == [("CHANGELOG.md", "changelog")]


def test_select_docs_keeps_page_that_mentions_a_changed_name():
    docs = {"docs/config.md": "Set `MAX_RETRIES` to change the limit."}
    analyze, _ = pr_check.select_docs(list(docs), {"MAX_RETRIES"}, read=docs.get)
    assert analyze == ["docs/config.md"]


def test_select_docs_skips_page_that_mentions_nothing_changed():
    docs = {"docs/deploy.md": "Run it behind nginx. MAX_RETRIES_EXTRA is unrelated."}  # whole words only
    analyze, skipped = pr_check.select_docs(list(docs), {"MAX_RETRIES"}, read=docs.get)
    assert analyze == [] and skipped[0][0] == "docs/deploy.md"


def finding(status, verdict="stale", **kw):
    f = {"section_id": "s2", "verdict": verdict, "diff_evidence": "+MAX_RETRIES = 5",
         "doc_evidence": "The client retries 3 times", "reason": "Default changed.",
         "suggested_text": "The client retries 5 times", "validation_status": status}
    f.update(kw)
    return f


def result(*findings):
    return [{"docs": "README.md", "headings": {"s2": "Retries"}, "report": {"findings": list(findings)}}]


def test_comment_shows_passed_stale_finding():
    c = pr_check.render_comment(result(finding("passed")), "qwen3:4b", False)
    assert c.startswith(pr_check.MARKER)
    assert "1 documentation section may be outdated" in c
    assert "`README.md` → Retries" in c and "The client retries 5 times" in c


def test_comment_hides_rejected_findings():
    c = pr_check.render_comment(result(finding("rejected", suggested_text="The client retries 10 times")), "m", False)
    assert c is None  # rejected only: nothing verified, so no comment


def test_comment_shows_unsure_as_worth_a_look_but_not_still_accurate():
    c = pr_check.render_comment(result(finding("not_applicable", verdict="unsure", reason="Env var may override it."),
                                       finding("not_applicable", verdict="still_accurate", reason="Fine as is.")),
                                "m", False)
    assert "Worth a look" in c and "Env var may override it." in c and "Fine as is." not in c


def test_comment_drops_leading_list_marker_from_quoted_docs():
    c = pr_check.render_comment(result(finding("passed", doc_evidence="- `TIMEOUT`: 10 seconds",
                                               suggested_text="* `TIMEOUT`: 30 seconds")), "m", False)
    assert "**Docs say:** `TIMEOUT`: 10 seconds" in c and "**Suggested fix:** `TIMEOUT`: 30 seconds" in c


def test_comment_neutralizes_mentions_and_newlines():
    c = pr_check.render_comment(result(finding("passed", reason="ping @alice\nnow")), "m", False)
    assert "@alice" not in c and "@​alice" in c and "ping @​alice now" in c


def test_end_to_end_mock_writes_comment_and_skips_unrelated_docs(tmp_path, monkeypatch):
    shutil.copy(SAMPLES / "tc01" / "README.md", tmp_path / "README.md")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "deploy.md").write_text("# Deploy\n\nRun behind nginx.\n")
    (tmp_path / "CHANGELOG.md").write_text("# Changelog\n\nget_setting raised KeyError.\n")
    monkeypatch.chdir(tmp_path)
    out = tmp_path / "comment.md"
    code = pr_check.main(["--diff", str(SAMPLES / "tc01" / "change.diff"),
                          "--docs", "README.md", "docs/**/*.md", "CHANGELOG.md",
                          "--backend", "mock", "--mock-response", str(FIX / "tc01_stale.json"),
                          "--out", str(out)])
    assert code == 0
    text = out.read_text()
    assert "[MOCK MODEL OUTPUT]" in text and "returns `None`" in text
    assert "deploy.md" not in text and "CHANGELOG" not in text


def test_invalid_diff_exits_1_before_any_model_call(tmp_path):
    bad = tmp_path / "notes.diff"
    bad.write_text("just some notes\n")
    assert pr_check.main(["--diff", str(bad), "--out", str(tmp_path / "c.md")]) == 1
    assert not (tmp_path / "c.md").exists()
