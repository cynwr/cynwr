"""The read-only investigation: where in an approved project are the code and tests for some terms?

It reads approved source files only (Python, HTML, JavaScript), never runs, imports, installs or changes
anything, and never follows links. Every file is re-checked just before it is read. File contents are treated
as data: nothing in them is interpreted as an instruction.

Two kinds of evidence, reported separately:
  * Python symbols: function and class names (parsed locally with `ast`, not executed) and file paths.
  * Text matches in HTML and JavaScript: lines where a term appears; only the identifiers on that line that
    contain a term are shown (`renderHistory`, `history-sidebar`), not the line itself.
"""
from __future__ import annotations

import ast
import hashlib
import os
import re
import stat
import time
from dataclasses import dataclass, field
from pathlib import Path

KINDS = {".py": "python", ".html": "markup", ".htm": "markup", ".js": "script", ".mjs": "script"}
SKIP_DIRS = {"venv", "env", "node_modules", "build", "dist", "vendor", "__pycache__", "site-packages",
             "data", "fixtures", "reference", "snapshots", "samples", "coverage", "htmlcov", "logs", "tmp"}
SECRET = re.compile(r"(^\.env|secret|credential|password|passwd|token|api[_-]?key|private|\.pem$|\.key$)", re.I)
SAFE_NAME = re.compile(r"^[\w ./+@-]+$")
MAX_FILES, MAX_FILE_BYTES, MAX_TOTAL_BYTES, MAX_SECONDS, SHOW = 2000, 512_000, 20_000_000, 120.0, 15
IDENT = re.compile(r"[A-Za-z_$][\w$-]{1,80}")
STOP = {"the", "and", "for", "with", "from", "into", "code", "codes", "test", "tests", "file", "files", "find",
        "show", "look", "where", "what", "that", "this", "about", "all", "any", "some", "related", "regarding",
        "please", "function", "functions", "class", "classes", "part", "parts", "thing", "things", "stuff",
        "brokkr", "repository", "repo", "project", "focus", "instead", "investigate", "search", "locate",
        "only", "just", "also", "on", "in", "of", "to", "a", "an", "it", "its", "my", "me"}


class Stop(Exception):
    """The task was revised or cancelled: stop without a result."""


@dataclass
class Hit:
    group: str          # "py-code" · "py-test" · "text-code" · "text-test"
    path: str
    line: int
    name: str           # symbol, or identifiers on the line
    terms: tuple

    @property
    def score(self):
        """More terms first; on a tie, named Python code, then tests, then HTML/JS words (names say more)."""
        order = {"py-code": 0, "py-test": 1, "text-code": 2, "text-test": 3}[self.group]
        return (-len(self.terms), order, -self.name.count(","), self.path, self.line)


@dataclass
class Result:
    terms: list
    files: dict = field(default_factory=dict)       # kind → files read
    skipped: dict = field(default_factory=dict)     # reason → count
    hits: list = field(default_factory=list)
    seconds: float = 0.0
    truncated: str = ""
    pins: str = ""


def normalize_terms(words) -> list[str]:
    """Search terms from spoken or typed words: lower case, no filler words, 1–8 terms. Words are never
    shortened ("Pisces" stays "pisces"); plural/singular matching happens at search time."""
    out = []
    for w in re.findall(r"[a-z0-9][a-z0-9_-]*", " ".join(words).lower() if not isinstance(words, str) else words.lower()):
        w = w.strip("-_")
        if len(w) < 3 or w in STOP:
            continue
        if w not in out:                              # kept exactly as said: "pisces", "socrates", "aries"
            out.append(w)
    return out[:8]


def _fold(text: str) -> str:
    return re.sub(r"[-_]", "", text.lower())


def _words(text: str) -> set:
    """Words of a line or name, splitting snake_case, kebab-case and camelCase ("onHistoryClick" → on, history,
    click), plus each adjacent pair joined ("side-bar" → sidebar)."""
    parts = [w.lower() for w in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+", text)]
    return set(parts) | {a + b for a, b in zip(parts, parts[1:])}


def _matches(text: str, terms: list) -> tuple:
    """A term matches a word that starts with it: "click" finds clicks and clicked; "story" doesn't find history."""
    words = _words(text)
    return tuple(t for t in terms if any(w.startswith(v) for v in _variants(_fold(t)) for w in words))


def _variants(term: str) -> tuple:
    """Spellings a term also matches (the term itself is never changed): "clicks" also finds "click"."""
    out = [term]
    if term.endswith("ies") and len(term) > 4:
        out.append(term[:-3] + "y")
    elif term.endswith("s") and not term.endswith("ss") and len(term) > 4:
        out.append(term[:-1])
    return tuple(out)


def _is_test(rel: str, name: str = "") -> bool:
    low = rel.lower()
    return low.startswith("tests/") or "/tests/" in low or Path(low).name.startswith("test_") \
        or low.endswith("_test.py") or ".test." in low or ".spec." in low or name.startswith("test_")


def _listing(root: Path, deadline: float, result: Result) -> list[tuple[Path, str]]:
    found = []

    def refuse(error):
        raise error
    for base, dirs, files in os.walk(root, onerror=refuse, followlinks=False):
        here = Path(base)
        keep = []
        for d in sorted(dirs):
            if d.startswith(".") or d.lower() in SKIP_DIRS or (here / d).is_symlink():
                result.skipped["folders skipped (hidden, dependencies, data)"] = \
                    result.skipped.get("folders skipped (hidden, dependencies, data)", 0) + 1
                continue
            keep.append(d)
        dirs[:] = keep
        for name in sorted(files):
            kind = KINDS.get(Path(name).suffix.lower())
            if kind is None:
                continue
            if name.startswith(".") or SECRET.search(name):
                result.skipped["possible secrets"] = result.skipped.get("possible secrets", 0) + 1
                continue
            found.append((here / name, kind))
        if len(found) > MAX_FILES:
            result.truncated = f"Stopped listing at {MAX_FILES} files (project larger than V0.1 handles)."
            return found[:MAX_FILES]
        if time.monotonic() > deadline:
            result.truncated = "Stopped listing at the time limit."
            return found
    return found


def _safe(root: Path, path: Path) -> str | None:
    """Re-checked just before reading: inside the approved folder, a regular file, no links, sane name, size."""
    try:
        info = os.lstat(path)
    except OSError:
        return "vanished"
    if not stat.S_ISREG(info.st_mode):
        return "not a regular file"
    resolved = path.resolve()
    if resolved != path or root not in resolved.parents:
        return "outside the project or through a link"
    rel = path.relative_to(root).as_posix()
    if not SAFE_NAME.match(rel):
        return "unusual file name"
    if info.st_size > MAX_FILE_BYTES:
        return "larger than 512 KB"
    return None


def investigate(root: str, terms: list, pins: dict | None = None, *, check=lambda done, total: True,
                pause=None, max_seconds: float = MAX_SECONDS) -> Result:
    """`check(done, total)` reports progress and returns False if the task was revised or cancelled."""
    started = time.monotonic()
    deadline = started + max_seconds
    base = Path(root)
    if base.resolve(strict=True) != base or not base.is_dir():
        raise ValueError("The project folder changed since it was approved.")
    result = Result(terms=list(terms))
    files = _listing(base, deadline, result)
    total, read_bytes = len(files), 0
    if not check(0, total):
        raise Stop()
    for i, (path, kind) in enumerate(files):
        if not check(i, total):
            raise Stop()
        if pause is not None:
            pause(i)
        if not check(i, total):              # revised or cancelled while paused
            raise Stop()
        if time.monotonic() > deadline:
            result.truncated = f"Stopped at the {int(max_seconds)} s time limit after {i} of {total} files."
            break
        why = _safe(base, path)
        if why:
            result.skipped[why] = result.skipped.get(why, 0) + 1
            continue
        if read_bytes + path.stat().st_size > MAX_TOTAL_BYTES:
            result.truncated = "Stopped at the 20 MB reading limit."
            break
        raw = path.read_bytes()
        read_bytes += len(raw)
        rel = path.relative_to(base).as_posix()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            result.skipped["not UTF-8 text"] = result.skipped.get("not UTF-8 text", 0) + 1
            continue
        result.files[kind] = result.files.get(kind, 0) + 1
        if kind == "python":
            _python(rel, text, terms, result)
        else:
            _text(rel, text, terms, result)
    if not check(total, total):
        raise Stop()
    result.pins = _pins(base, pins or {})
    result.seconds = time.monotonic() - started
    return result


def _python(rel: str, text: str, terms: list, result: Result) -> None:
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError, RecursionError):
        result.skipped["Python that didn't parse"] = result.skipped.get("Python that didn't parse", 0) + 1
        return
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            found = _matches(rel + " " + node.name, terms)
            if found:
                group = "py-test" if _is_test(rel, node.name) else "py-code"
                result.hits.append(Hit(group, rel, node.lineno, node.name, found))


def _text(rel: str, text: str, terms: list, result: Result) -> None:
    group = "text-test" if _is_test(rel) else "text-code"
    for n, line in enumerate(text.splitlines(), 1):
        if len(line) > 4000:
            continue                                         # minified or embedded data: not useful evidence
        found = _matches(line, terms)
        if not found:
            continue
        names = []
        for ident in IDENT.findall(line):
            if _matches(ident, terms) and ident not in names:
                names.append(ident)
        if names:
            result.hits.append(Hit(group, rel, n, ", ".join(names[:4]), found))


def _pins(root: Path, pins: dict) -> str:
    if not pins:
        return ""
    differ = []
    for name, sha in pins.items():
        p = root / name
        if KINDS.get(p.suffix.lower()) is None:
            continue                                         # only source files are read, never data
        try:
            if _safe(root, p) is None and hashlib.sha256(p.read_bytes()).hexdigest() != sha:
                differ.append(name)
        except OSError:
            differ.append(name)
    return ("The pinned source files match the version Huginn was reviewed against." if not differ else
            "Changed since Huginn's review: " + ", ".join(differ) + ".")


TITLES = {"py-code": "Python code (function and class names)", "py-test": "Python tests (function and class names)",
          "text-code": "HTML / JavaScript text matches (UI)", "text-test": "HTML / JavaScript text matches in tests"}


def report(task_id: int, rev: int, project: str, result: Result) -> tuple[str, str]:
    """(concise summary, full Markdown report)."""
    groups = {g: sorted((h for h in result.hits if h.group == g), key=lambda h: h.score) for g in TITLES}
    counts = {g: len(v) for g, v in groups.items()}
    nfiles = sum(result.files.values())
    best = sorted(result.hits, key=lambda h: h.score)[:3]
    if result.hits:
        top = "; ".join(f"{h.path}:{h.line} {h.name.split(', ')[0]}" for h in best)
        summary = (f"{len(result.hits)} matches in {len({h.path for h in result.hits})} files "
                   f"({counts['py-code']} code, {counts['py-test']} test, "
                   f"{counts['text-code'] + counts['text-test']} HTML/JS). Best: {top}.")
    else:
        summary = f"No matches for {', '.join(result.terms)} in {nfiles} files read."
    lines = [f"# Task {task_id} · revision {rev}: {project} investigation", "",
             f"**Search terms:** {', '.join(result.terms)}", "",
             f"Read-only scan of the approved {project} folder. Files read: "
             + ", ".join(f"{n} {k}" for k, n in sorted(result.files.items())) + f" ({result.seconds:.1f} s).",
             "The scanner did not execute the source files.", "", "## Summary", "", summary]
    for g, title in TITLES.items():
        lines += ["", f"## {title}", ""]
        if not groups[g]:
            lines.append("No matches.")
        for h in groups[g][:SHOW]:
            lines.append(f"- `{h.path}:{h.line}` · `{h.name}` (matched: {', '.join(h.terms)})")
        if len(groups[g]) > SHOW:
            lines.append(f"- … and {len(groups[g]) - SHOW} more.")
    limits = ["Evidence is names and text only: a match is a place to look, not a diagnosis.",
              "Python is matched by function/class names and paths; HTML/JavaScript by the words on a line.",
              "Line numbers refer to the files as they were at scan time."]
    if result.skipped:
        limits.append("Skipped: " + ", ".join(f"{n} {why}" for why, n in sorted(result.skipped.items())) + ".")
    if result.truncated:
        limits.append(result.truncated)
    if result.pins:
        limits.append(result.pins)
    lines += ["", "## Limitations", ""] + [f"- {x}" for x in limits]
    return summary, "\n".join(lines) + "\n"
