"""Step 4: guardrails G1-G6 (SPEC section 6). Only this module sets validation_status.

Each check is a pure function returning (ok, reason). `validate` applies them in order.
"""

import ast
import re

from docdrift.diff_parser import ParsedDiff
from docdrift.sections import Section

VERDICTS = {"stale", "still_accurate", "unsure"}
QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "`": ""})
MIN_DIFF_EVIDENCE = 5  # shortest diff_evidence (chars) allowed to match part of a diff line

NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")
BACKTICK_RE = re.compile(r"`([^`]+)`")
SNAKE_RE = re.compile(r"\b[A-Za-z0-9]*_[A-Za-z0-9_]*\b")
CAMEL_RE = re.compile(r"\b[A-Za-z]+[a-z0-9][A-Z][A-Za-z0-9]*\b|\b[A-Z][a-z0-9]+[A-Z][A-Za-z0-9]*\b")


def normalize(text: str) -> str:
    """Collapse whitespace and unify quote characters (backticks are dropped)."""
    return " ".join(text.translate(QUOTES).split())


def strip_diff_prefix(line: str) -> str:
    return line[1:] if line[:1] in "+-" else line


# --- G1 ---------------------------------------------------------------------

def check_section_scope(finding: dict, sent_ids: set[str]) -> tuple[bool, str]:
    sid = finding.get("section_id")
    if sid in sent_ids:
        return True, ""
    return False, f"G1: section_id {sid!r} was not sent to the model (sent: {', '.join(sorted(sent_ids))})"


# --- G2 ---------------------------------------------------------------------

def check_diff_evidence(evidence: str, diff: ParsedDiff) -> tuple[bool, str]:
    pieces = [normalize(strip_diff_prefix(p.strip())) for p in evidence.splitlines() if p.strip()]
    if not pieces:
        return False, "G2: diff_evidence is empty"
    diff_lines = [normalize(l[1:]) for l in diff.all_lines()]
    for piece in pieces:
        exact = piece in diff_lines
        partial = len(piece) >= MIN_DIFF_EVIDENCE and any(piece in l for l in diff_lines)
        if not (exact or partial):
            return False, f"G2: diff_evidence {piece!r} not found in the diff"
    return True, ""


def check_doc_evidence(evidence: str, section: Section) -> tuple[bool, str]:
    needle = normalize(evidence)
    if not needle:
        return False, "G2: doc_evidence is empty"
    if needle not in normalize(section.text):
        return False, f"G2: doc_evidence {evidence!r} not found in section {section.id}"
    return True, ""


# --- G3 ---------------------------------------------------------------------

def check_verdict(finding: dict) -> tuple[bool, str]:
    if finding.get("verdict") in VERDICTS:
        return True, ""
    return False, f"G3: invalid verdict {finding.get('verdict')!r}"


# --- G4 ---------------------------------------------------------------------

def check_contained_edit(evidence: str, suggested: str, section: Section) -> tuple[bool, str]:
    count = normalize(section.text).count(normalize(evidence))
    if count != 1:
        return False, f"G4: doc_evidence occurs {count} times in section {section.id}; replacement is ambiguous"
    if normalize(suggested) == normalize(evidence):
        return False, "G4: suggested_text is identical to doc_evidence; the fix changes nothing"
    return True, ""


# --- G5 ---------------------------------------------------------------------

def value_tokens(text: str) -> set[str]:
    """Numbers and identifiers (backticked, snake_case, CamelCase) in text."""
    tokens = set(NUMBER_RE.findall(text))
    tokens.update(t.strip() for t in BACKTICK_RE.findall(text))
    plain = BACKTICK_RE.sub(" ", text)
    tokens.update(SNAKE_RE.findall(plain))
    tokens.update(CAMEL_RE.findall(plain))
    return {t for t in tokens if t and t != "_"}


def _contains_token(haystack: str, token: str) -> bool:
    return re.search(r"(?<![\w.])" + re.escape(token) + r"(?![\w])", haystack) is not None


def check_supported_values(suggested: str, doc_evidence: str, diff: ParsedDiff) -> tuple[bool, str]:
    added = "\n".join(diff.added_lines())
    evidence = doc_evidence.replace("`", "")
    for token in sorted(value_tokens(suggested)):
        if _contains_token(evidence, token) or _contains_token(added, token):
            continue
        return False, f"G5: {token!r} in suggested_text is not in doc_evidence or any added diff line"
    return True, ""


# --- G6 ---------------------------------------------------------------------

def _signature(line: str):
    """(name, positional, keyword-only, *args, **kwargs) of a one-line def, or None.

    Each parameter is (name, default source or None).
    """
    try:
        node = ast.parse(line.strip() + "\n    pass").body[0]
    except SyntaxError:
        return None
    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return None
    a = node.args
    positional = a.posonlyargs + a.args
    defaults = [None] * (len(positional) - len(a.defaults)) + a.defaults
    pos = [(p.arg, d and ast.unparse(d)) for p, d in zip(positional, defaults)]
    kw = [(p.arg, d and ast.unparse(d)) for p, d in zip(a.kwonlyargs, a.kw_defaults)]
    star = a.vararg.arg if a.vararg else None
    stars = a.kwarg.arg if a.kwarg else None
    return node.name, pos, kw, star, stars


def added_defaults(old: str, new: str) -> dict[str, str] | None:
    """New parameters {name: default} if `new` only appends defaulted parameters to `old`, else None."""
    o, n = _signature(old), _signature(new)
    if not o or not n or o[0] != n[0] or o[3:] != n[3:]:
        return None
    if n[1][:len(o[1])] != o[1] or any(p not in n[2] for p in o[2]):
        return None
    extra = n[1][len(o[1]):] + [p for p in n[2] if p not in o[2]]
    if not extra or any(d is None for _, d in extra):
        return None
    return dict(extra)


def with_defaults(line: str, defaults: dict[str, str]) -> str:
    """Replace each new parameter by its default (inside f-string braces too)."""
    for name, default in defaults.items():
        try:
            value = ast.literal_eval(default)
        except (ValueError, SyntaxError):
            value = None
        if isinstance(value, str):
            line = line.replace("{" + name + "}", value)
        line = re.sub(r"\b" + re.escape(name) + r"\b", lambda _: default, line)
    return line


def check_backward_compatible(diff: ParsedDiff) -> tuple[bool, str]:
    """Fails (ok=False) when the diff only adds parameters with defaults, so old calls behave as before."""
    pairs = []
    for f in diff.files:
        for h in f.hunks:
            if len(h.removed) != len(h.added):
                return True, ""
            pairs += zip(h.removed, h.added)
    defaults, rest = {}, []
    for old, new in pairs:
        extra = added_defaults(old, new)
        if extra:
            defaults.update(extra)
        elif normalize(old) != normalize(new):
            rest.append((old, new))
    if not defaults:
        return True, ""
    if any(normalize(with_defaults(new, defaults)) != normalize(old) for old, new in rest):
        return True, ""
    names = ", ".join(f"{k}={v}" for k, v in defaults.items())
    return False, (f"G6: the change only adds parameters with defaults ({names}); "
                   "existing calls behave as before, so the docs can't have become wrong")


def new_optional_params(diff: ParsedDiff) -> dict[str, str]:
    """Parameters with defaults that the diff adds to an existing one-line def, matched by function name."""
    removed = {s[0]: l for l in (x for f in diff.files for h in f.hunks for x in h.removed)
               if (s := _signature(l))}
    params = {}
    for line in (x for f in diff.files for h in f.hunks for x in h.added):
        sig = _signature(line)
        if sig and sig[0] in removed:
            params.update(added_defaults(removed[sig[0]], line) or {})
    return params


def check_not_only_optional(suggested: str, evidence: str, diff: ParsedDiff) -> tuple[bool, str]:
    """Fails when the fix differs from the docs only by mentioning newly added optional parameters."""
    params = new_optional_params(diff)
    text = suggested
    for name in params:
        text = re.sub(r",\s*" + re.escape(name) + r"\b(\s*=\s*[^,)]*)?", "", text)
    if params and normalize(text) == normalize(evidence):
        return False, (f"G6: the fix only adds the optional parameter(s) {', '.join(params)}; "
                       "docs that leave out an optional parameter are incomplete, not wrong")
    return True, ""


# --- apply all ----------------------------------------------------------------

def validate(finding: dict, sections: list[Section], diff: ParsedDiff) -> dict:
    """Return a copy of finding with validation_status (and rejection_reason) set."""
    f = dict(finding)
    f.pop("validation_status", None)  # never trust a status coming from the model
    f.pop("rejection_reason", None)
    by_id = {s.id: s for s in sections}

    def reject(reason: str) -> dict:
        f["validation_status"] = "rejected"
        f["rejection_reason"] = reason
        return f

    for ok, reason in (check_section_scope(f, set(by_id)), check_verdict(f)):
        if not ok:
            return reject(reason)
    section = by_id[f["section_id"]]

    for ok, reason in (
        check_diff_evidence(f.get("diff_evidence", ""), diff),
        check_doc_evidence(f.get("doc_evidence", ""), section),
    ):
        if not ok:
            return reject(reason)

    if f["verdict"] != "stale":
        f.pop("suggested_text", None)  # G3: no fix for unsure / still_accurate
        f["validation_status"] = "not_applicable"
        return f

    ok, reason = check_backward_compatible(diff)
    if not ok:
        return reject(reason)

    suggested = (f.get("suggested_text") or "").strip()
    if suggested:
        for ok, reason in (
            check_not_only_optional(suggested, f["doc_evidence"], diff),
            check_contained_edit(f["doc_evidence"], suggested, section),
            check_supported_values(suggested, f["doc_evidence"], diff),
        ):
            if not ok:
                return reject(reason)
    f["validation_status"] = "passed"
    return f
