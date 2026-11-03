"""DocDrift live demo: a web page around the unchanged CLI.

It runs `python3 main.py ...` exactly as you would in a terminal and shows the report.
No DocDrift logic lives here; the guardrails and the decision stay in docdrift/.
Run locally: streamlit run demo_app/app.py
"""

import json
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
MODEL = "qwen3:4b"
MAX_INPUT_CHARS = 60_000
RUN_TIMEOUT = 360  # seconds; the Ollama call itself times out at 300

# (folder, title, what the case is, expected outcome, mock fixture or None)
CASES = [
    ("tc01", "TC-01 · Return value changed",
     "`get_setting` now returns `None` for a missing setting, but the README still says it raises `KeyError`.",
     "Stale, with a suggested fix that passes every guardrail.", "tc01_stale.json"),
    ("tc02", "TC-02 · New optional parameter",
     "`greet` gains an optional parameter but still works the way the README describes.",
     "Still accurate, nothing to fix. Small models often wrongly say stale here; the guardrails reject their fixes.",
     None),
    ("tc03", "TC-03 · Retry limit 3 → 5",
     "The retry limit goes from 3 to 5, but the README still says \"retries 3 times\".",
     "Stale. The mock answer deliberately suggests \"10 retries\"; guardrail G5 rejects it because 10 appears nowhere.",
     "tc03_unsupported_value.json"),
    ("tc04", "TC-04 · Not a diff",
     "The \"diff\" file is someone's notes, not a code change.",
     "Error with exit code 1. Input is checked first, so the model is never called.", None),
    ("tc05", "TC-05 · Answer cites the wrong section",
     "Same retry change as TC-03. The mock answer cites section `s9`, which was never sent to the model.",
     "Rejected by guardrail G1 (section scope).", "tc05_bad_section.json"),
    ("tc06", "TC-06 · Default that an env var can override",
     "The default log level changes from INFO to WARNING, but an environment variable can override it.",
     "Should be \"unsure\". Known weakness: the model confidently says stale and every guardrail passes.", None),
    ("tc07", "TC-07 · No shared words",
     "`timeout=None` becomes `30`; the README says \"requests wait as long as the server takes\" and never says \"timeout\".",
     "Stale, with a fix that passes G5.", None),
]

EXIT_MEANING = {
    0: ("success", "Report produced"),
    1: ("error", "Invalid input (exit 1). The model was not called."),
    2: ("error", "Bad command-line usage (exit 2)."),
    3: ("error", "Model backend unavailable or returned unusable output (exit 3)."),
}

GUARDRAILS = """
| Guardrail | Rejects a finding when… |
|---|---|
| **G1** Section scope | it names a section that wasn't sent to the model |
| **G2** Verifiable evidence | its quoted diff line or README text doesn't exist |
| **G3** Fixed verdicts | its verdict isn't stale / still_accurate / unsure; unsure never carries a fix |
| **G4** Contained edits | the quoted README text isn't unique in its section, or the fix changes nothing |
| **G5** No unsupported values | the fix adds a number or name that isn't in the README text or the diff |
"""

CSS = """
<style>
.block-container {max-width: 920px; padding-top: 2.2rem;}
.dd-tag {display:inline-block; padding:2px 10px; border-radius:999px; font-size:0.8rem;
         background:rgba(99,102,241,0.12); color:rgb(79,70,229); margin-right:6px; font-weight:600;}
.dd-sub {font-size:1.08rem; opacity:0.85; margin-top:-0.6rem;}
.dd-step {font-size:0.78rem; letter-spacing:0.08em; text-transform:uppercase; opacity:0.6; font-weight:700;
          margin-bottom:-0.4rem;}
</style>
"""


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def model_ready() -> bool:
    """True once the container's background `ollama pull` has finished (see start.sh)."""
    try:
        with urllib.request.urlopen("http://localhost:11434/api/tags", timeout=2) as resp:
            names = {m.get("name") for m in json.loads(resp.read()).get("models", [])}
    except OSError:
        return False
    return MODEL in names


def run_cli(args: list[str], cwd: Path, status_box) -> tuple[int, str, str, float]:
    """Run main.py as a subprocess, updating a live timer. Returns (exit code, stdout, stderr, seconds)."""
    cmd = [sys.executable, str(ROOT / "main.py")] + args
    start = time.time()
    proc = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    while proc.poll() is None:
        elapsed = time.time() - start
        if elapsed > RUN_TIMEOUT:
            proc.kill()
            break
        status_box.update(label=f"Running… {elapsed:.0f}s")
        time.sleep(1)
    out, err = proc.communicate()
    code = proc.returncode if proc.returncode is not None else 3
    if code < 0:  # killed by the timeout above
        code, err = 3, f"Run stopped after {RUN_TIMEOUT}s. The free CPU may be busy with another run; try again."
    return code, out, err, time.time() - start


st.set_page_config(page_title="DocDrift demo", page_icon="📄", layout="centered")
st.markdown(CSS, unsafe_allow_html=True)

with st.sidebar:
    st.markdown("### About this demo")
    st.markdown(
        "This page runs the **same command-line tool** as the repo, `python3 main.py`, and shows its report. "
        "Nothing here changes how DocDrift decides.\n\n"
        f"**Speed:** the real model ({MODEL}) runs on Hugging Face's free CPU, so a run takes about "
        "**1.5–3 minutes**. On a laptop GPU (Apple M2) it takes about 20–45 seconds. "
        "Mock runs are instant.\n\n"
        "If two people run at the same time, the second run waits for the first."
    )
    st.markdown("### Guardrails")
    st.markdown(GUARDRAILS)
    st.caption("Passing the guardrails confirms the evidence exists, not that the fix is right. "
               "A human makes the final call.")
    st.markdown("[Source code on GitHub](https://github.com/Pranavvr/docdrift)")

st.markdown('<span class="dd-tag">LLM interprets</span><span class="dd-tag">Python verifies</span>',
            unsafe_allow_html=True)
st.title("DocDrift")
st.markdown('<p class="dd-sub">Give it a code diff and a README. It flags sections the change may have made '
            'wrong, quotes the evidence from both, and suggests a precise fix. Every model claim is checked '
            'by five guardrails before it is shown as accepted. Nothing is edited automatically.</p>',
            unsafe_allow_html=True)

st.write("")
st.markdown('<p class="dd-step">Step 1 · Input</p>', unsafe_allow_html=True)
source = st.radio("Input", ["Sample case", "Paste your own"], horizontal=True, label_visibility="collapsed")

fixture = None
if source == "Sample case":
    titles = [c[1] for c in CASES]
    choice = st.selectbox("Sample case", titles)
    folder, _, what, expected, fixture = CASES[titles.index(choice)]
    st.markdown(f"{what}  \n**Expected:** {expected}")
    diff_text = read(ROOT / "samples" / folder / "change.diff")
    docs_text = read(ROOT / "samples" / folder / "README.md")
    tab_diff, tab_docs = st.tabs(["change.diff", "README.md"])
    tab_diff.code(diff_text, language="diff")
    tab_docs.code(docs_text, language="markdown")
else:
    folder = None
    st.caption("Paste a unified Git diff (for example, the output of `git diff`) and a Markdown README. "
               "Only `.py` files in the diff are analyzed.")
    diff_text = st.text_area("Code diff", height=220, placeholder="diff --git a/app.py b/app.py\n...")
    docs_text = st.text_area("README (Markdown)", height=220, placeholder="# My project\n...")

st.write("")
st.markdown('<p class="dd-step">Step 2 · Model</p>', unsafe_allow_html=True)
options = [f"Real model ({MODEL}, about 1.5–3 min)"]
if fixture:
    options.append("Mock model (pre-written answer, instant)")
backend = st.radio("Model", options, horizontal=True, label_visibility="collapsed")
use_mock = backend.startswith("Mock")
if use_mock:
    st.caption(f"Returns the fixed answer in `tests/fixtures/{fixture}` instead of calling a model, so the "
               "result is the same every time. The report is labelled [MOCK MODEL OUTPUT].")
elif fixture is None and source == "Sample case" and folder != "tc04":
    st.caption("No mock answer exists for this case, so only the real model is available.")

waiting_for_model = not use_mock and folder != "tc04" and not model_ready()
if waiting_for_model:
    st.info("The model is still loading after the Space started (about 1–2 minutes). "
            + ("Mock runs work now. " if fixture else "")
            + "Click below to check again.")
    st.button("Check again")

st.write("")
if st.button("Run DocDrift", type="primary", use_container_width=True, disabled=waiting_for_model):
    if not diff_text.strip() or not docs_text.strip():
        st.warning("Both the diff and the README are needed.")
        st.stop()
    if len(diff_text) > MAX_INPUT_CHARS or len(docs_text) > MAX_INPUT_CHARS:
        st.warning(f"This demo accepts up to {MAX_INPUT_CHARS:,} characters per input. "
                   "Run the CLI locally for larger files.")
        st.stop()

    with tempfile.TemporaryDirectory() as tmp:
        if folder:
            cwd = ROOT
            args = ["--diff", f"samples/{folder}/change.diff", "--docs", f"samples/{folder}/README.md"]
        else:
            # Pasted text goes to a throwaway folder so the report shows plain file names.
            cwd = Path(tmp)
            (cwd / "change.diff").write_text(diff_text, encoding="utf-8")
            (cwd / "README.md").write_text(docs_text, encoding="utf-8")
            args = ["--diff", "change.diff", "--docs", "README.md"]
        if use_mock:
            args += ["--backend", "mock", "--mock-response", str(ROOT / "tests" / "fixtures" / fixture)]
        else:
            args += ["--model", MODEL]

        shown = "python3 main.py " + " ".join(a.replace(str(ROOT) + "/", "") for a in args)
        with st.status("Starting…", expanded=True) as status:
            st.code(shown, language="bash")
            if not use_mock:
                st.write("Sending the diff and README sections to the model, then running the guardrails.")
            code, out, err, secs = run_cli(args, cwd, status)
            kind, meaning = EXIT_MEANING.get(code, ("error", f"Exit code {code}"))
            status.update(label=f"{meaning} · {secs:.0f}s", state="complete" if code == 0 else "error",
                          expanded=False)

    if code == 0:
        with st.container(border=True):
            st.markdown(out)
        with st.expander("Raw terminal output"):
            st.code(out, language="markdown")
    else:
        st.error(meaning)
        st.code(err.strip() or "(no error message)", language="text")
