"""Lossless dual comment-mode switcher separating zero-comment agent edits from human-reviewed code."""

from __future__ import annotations

import argparse
import ast
import io
import json
import re
import sys
import tokenize
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict


class CommentEntry(TypedDict):
    placement: str
    anchor: str
    occurrence: int
    indent: str
    text: str

ROOT = Path(__file__).resolve().parent.parent
TRACKED_DIRS = ("src", "web/src", "tests", "scripts")
TRACKED_EXTS = {".py", ".ts", ".css"}
SKIP_PARTS = {"__pycache__", "node_modules", "dist", ".venv", ".git"}
STATE_FILE = ".code-mode/state.json"
BANK_FILE = ".code-mode/human-comments.json"

@dataclass(frozen=True)
class Span:
    start: int
    end: int
    kind: str
    text: str
    replace: str = ""

def iter_tracked_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for rel_dir in TRACKED_DIRS:
        base = root / rel_dir
        if not base.exists():
            continue
        for path in sorted(base.rglob("*")):
            if not path.is_file():
                continue
            if path.suffix not in TRACKED_EXTS:
                continue
            if path.name.endswith(".d.ts"):
                continue
            if any(part in SKIP_PARTS for part in path.relative_to(root).parts):
                continue
            files.append(path)
    return files

def _line_offsets(source: str) -> list[int]:
    offsets = [0]
    for idx, ch in enumerate(source):
        if ch == "\n":
            offsets.append(idx + 1)
    return offsets

def _pos_to_offset(offsets: list[int], lineno: int, col: int) -> int:
    return offsets[lineno - 1] + col

_PRESERVED_LICENSE_RE = re.compile(r"spdx-license-identifier:|copyright\b", re.IGNORECASE)
_PRESERVED_INVARIANT_RE = re.compile(r"\b(?:SAFETY|INVARIANT|shortcut):")
_PRESERVED_PY_DIRECTIVE_RE = re.compile(
    r"^(?:type:\s*ignore|noqa|pyright:|pragma:)",
    re.IGNORECASE,
)
_PRESERVED_TS_DIRECTIVE_RE = re.compile(
    r"^(?:@ts-expect-error|@ts-ignore|eslint-disable|c8\s+ignore|<reference\b)",
    re.IGNORECASE,
)
_PRESERVED_CSS_DIRECTIVE_RE = re.compile(
    r"^(?:eslint-disable|stylelint-disable)",
    re.IGNORECASE,
)


def _strip_comment_delimiters(text: str, ext: str) -> str:
    stripped = text.strip()
    if ext == ".py" and stripped.startswith("#"):
        return stripped[1:].strip()
    if ext == ".ts" and stripped.startswith("///"):
        return stripped[3:].strip()
    if ext == ".ts" and stripped.startswith("//"):
        return stripped[2:].strip()
    if stripped.startswith("/*") and stripped.endswith("*/"):
        return stripped[2:-2].strip()
    return stripped


# Preserve executable directives, license headers, and safety invariants even in agent mode.
def _is_preserved_comment(text: str, ext: str, line_no: int = 0) -> bool:
    raw = text.strip()
    if ext == ".py" and line_no == 1 and raw.startswith("#!"):
        return True
    body = _strip_comment_delimiters(raw, ext)
    if _PRESERVED_LICENSE_RE.search(body):
        return True
    if _PRESERVED_INVARIANT_RE.search(body):
        return True
    if ext == ".py" and _PRESERVED_PY_DIRECTIVE_RE.match(body):
        return True
    if ext == ".ts" and _PRESERVED_TS_DIRECTIVE_RE.match(body):
        return True
    if ext == ".css" and _PRESERVED_CSS_DIRECTIVE_RE.match(body):
        return True
    return False


def _scan_python_spans(source: str) -> list[Span]:
    offsets = _line_offsets(source)
    spans: list[Span] = []

    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    except tokenize.TokenError as exc:
        raise ValueError(f"Python tokenize error: {exc}") from exc

    for tok in tokens:
        if tok.type == tokenize.COMMENT:
            if _is_preserved_comment(tok.string, ".py", line_no=tok.start[0]):
                continue
            start = _pos_to_offset(offsets, tok.start[0], tok.start[1])
            end = _pos_to_offset(offsets, tok.end[0], tok.end[1])
            spans.append(Span(start=start, end=end, kind="comment", text=tok.string))

    tree = ast.parse(source)

    def _visit_body(node: ast.AST) -> None:
        body = getattr(node, "body", None)
        if isinstance(body, list) and body:
            first = body[0]
            if (
                isinstance(first, ast.Expr)
                and isinstance(first.value, ast.Constant)
                and isinstance(first.value.value, str)
                and first.end_lineno is not None
                and first.end_col_offset is not None
            ):
                start = _pos_to_offset(offsets, first.lineno, first.col_offset)
                end = _pos_to_offset(offsets, first.end_lineno, first.end_col_offset)
                needs_pass = not isinstance(node, ast.Module) and len(body) == 1
                replace = "pass" if needs_pass else ""
                spans.append(
                    Span(
                        start=start,
                        end=end,
                        kind="docstring",
                        text=source[start:end],
                        replace=replace,
                    )
                )
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                _visit_body(child)

    _visit_body(tree)
    spans.sort(key=lambda s: s.start)
    return spans

_TS_REGEX_PREFIX_KEYWORDS = {
    "return",
    "throw",
    "case",
    "of",
    "in",
    "instanceof",
    "typeof",
    "void",
    "delete",
    "new",
    "yield",
    "await",
    "do",
    "else",
}

def _can_start_regex(source: str, idx: int) -> bool:
    j = idx - 1
    while j >= 0 and source[j] in " \t\r\n":
        j -= 1
    if j < 0:
        return True
    ch = source[j]
    if ch in "([,{;:?=!&|^~+-*%<>":
        return True
    if ch.isalnum() or ch in "_$":
        k = j
        while k >= 0 and (source[k].isalnum() or source[k] in "_$"):
            k -= 1
        word = source[k + 1 : j + 1]
        if word in _TS_REGEX_PREFIX_KEYWORDS:
            return True
        return False
    return False

# State-machine lexer avoids corrupting URLs, regex literals, or template expressions.
def _scan_ts_spans(source: str) -> list[Span]:
    spans: list[Span] = []
    n = len(source)
    i = 0
    mode_stack: list[str] = ["code"]
    brace_depth_stack: list[int] = []

    while i < n:
        state = mode_stack[-1]
        ch = source[i]
        nxt = source[i + 1] if i + 1 < n else ""

        if state == "template":
            if ch == "\\":
                i += 2
                continue
            if ch == "`":
                mode_stack.pop()
                i += 1
                continue
            if ch == "$" and nxt == "{":
                mode_stack.append("code")
                brace_depth_stack.append(1)
                i += 2
                continue
            i += 1
            continue

        if ch in ("'", '"'):
            quote = ch
            i += 1
            while i < n:
                if source[i] == "\\":
                    i += 2
                    continue
                if source[i] == quote:
                    i += 1
                    break
                i += 1
            continue

        if ch == "`":
            mode_stack.append("template")
            i += 1
            continue

        if ch == "/" and nxt == "/":
            start = i
            i += 2
            while i < n and source[i] != "\n":
                i += 1
            text = source[start:i]
            if not _is_preserved_comment(text, ".ts"):
                spans.append(Span(start=start, end=i, kind="line", text=text))
            continue

        if ch == "/" and nxt == "*":
            start = i
            i += 2
            while i + 1 < n and not (source[i] == "*" and source[i + 1] == "/"):
                i += 1
            end = min(n, i + 2)
            text = source[start:end]
            if not _is_preserved_comment(text, ".ts"):
                spans.append(Span(start=start, end=end, kind="block", text=text))
            i = end
            continue

        if ch == "/" and _can_start_regex(source, i):
            i += 1
            in_class = False
            while i < n:
                rc = source[i]
                if rc == "\\":
                    i += 2
                    continue
                if rc == "[":
                    in_class = True
                    i += 1
                    continue
                if rc == "]":
                    in_class = False
                    i += 1
                    continue
                if rc == "/" and not in_class:
                    i += 1
                    while i < n and source[i].isalpha():
                        i += 1
                    break
                if rc == "\n":
                    break
                i += 1
            continue

        if brace_depth_stack:
            if ch == "{":
                brace_depth_stack[-1] += 1
            elif ch == "}":
                brace_depth_stack[-1] -= 1
                if brace_depth_stack[-1] == 0:
                    brace_depth_stack.pop()
                    mode_stack.pop()

        i += 1

    return spans

# CSS comments are strictly /* ... */ so hex color literals and #id selectors stay intact.
def _scan_css_spans(source: str) -> list[Span]:
    spans: list[Span] = []
    n = len(source)
    i = 0

    while i < n:
        ch = source[i]
        nxt = source[i + 1] if i + 1 < n else ""

        if ch in ("'", '"'):
            quote = ch
            i += 1
            while i < n:
                if source[i] == "\\":
                    i += 2
                    continue
                if source[i] == quote:
                    i += 1
                    break
                i += 1
            continue

        if ch == "/" and nxt == "*":
            start = i
            i += 2
            while i + 1 < n and not (source[i] == "*" and source[i + 1] == "/"):
                i += 1
            end = min(n, i + 2)
            text = source[start:end]
            if not _is_preserved_comment(text, ".css"):
                spans.append(Span(start=start, end=end, kind="block", text=text))
            i = end
            continue

        i += 1

    return spans

def scan_comments(source: str, ext: str) -> list[Span]:
    if ext == ".py":
        return _scan_python_spans(source)
    if ext == ".ts":
        return _scan_ts_spans(source)
    if ext == ".css":
        return _scan_css_spans(source)
    return []

def strip_comments(source: str, ext: str) -> str:
    spans = scan_comments(source, ext)
    if not spans:
        return source

    edits: list[tuple[int, int, str]] = []
    for span in spans:
        s = span.start
        e = span.end
        line_start = source.rfind("\n", 0, s) + 1
        line_end = source.find("\n", e)
        if line_end == -1:
            line_end = len(source)

        before = source[line_start:s]
        after = source[e:line_end]

        if span.replace:
            edits.append((s, e, span.replace))
            continue

        if before.strip() == "" and after.strip() == "":
            cut_end = line_end + 1 if line_end < len(source) else line_end
            edits.append((line_start, cut_end, ""))
        elif after.strip() == "" and before.strip() != "":
            trim_start = s
            while trim_start > line_start and source[trim_start - 1] in " \t":
                trim_start -= 1
            edits.append((trim_start, e, ""))
        else:
            edits.append((s, e, ""))

    parts: list[str] = []
    cursor = 0
    for start, end, repl in sorted(edits, key=lambda x: x[0]):
        if start < cursor:
            continue
        parts.append(source[cursor:start])
        parts.append(repl)
        cursor = end
    parts.append(source[cursor:])
    cleaned = "".join(parts)

    max_newlines = "\n\n\n\n" if ext == ".py" else "\n\n\n"
    keep_newlines = "\n\n\n" if ext == ".py" else "\n\n"
    while max_newlines in cleaned:
        cleaned = cleaned.replace(max_newlines, keep_newlines)
    return cleaned

def _next_anchor_line(lines: list[str], from_idx: int) -> tuple[int, str] | None:
    for idx in range(from_idx, len(lines)):
        stripped = lines[idx].strip()
        if not stripped:
            continue
        if stripped.startswith(("#", "//", "/*", "*")):
            continue
        if stripped.startswith(('"""', "'''")):
            continue
        return idx, stripped
    return None

def _count_anchor_occurrence(lines: list[str], target_idx: int, anchor: str) -> int:
    count = 0
    for idx in range(target_idx):
        if lines[idx].strip() == anchor:
            count += 1
    return count

def harvest_comments(source: str, ext: str) -> list[CommentEntry]:
    spans = scan_comments(source, ext)
    if not spans:
        return []

    stripped_source = strip_comments(source, ext)
    stripped_lines = stripped_source.splitlines()

    entries: list[CommentEntry] = []
    for span in spans:
        line_start = source.rfind("\n", 0, span.start) + 1
        line_end = source.find("\n", span.end)
        if line_end == -1:
            line_end = len(source)
        before_on_line = source[line_start:span.start]
        after_on_line = source[span.end:line_end]
        indent = source[line_start:span.start] if before_on_line.strip() == "" else ""

        prefix_lines = source[:span.start].splitlines()
        cur_line_idx = max(0, len(prefix_lines) - (1 if not source[:span.start].endswith("\n") and prefix_lines else 0))

        if span.kind == "docstring" and ext == ".py":
            prev_lines = source[:span.start].splitlines()
            if cur_line_idx == 0 or not any(line.strip() and not line.strip().startswith("#!") for line in prev_lines):
                entries.append(
                    {
                        "placement": "module_top",
                        "anchor": "",
                        "occurrence": 0,
                        "indent": "",
                        "text": span.text,
                    }
                )
            else:
                def_idx = cur_line_idx - 1
                while def_idx >= 0 and not source.splitlines()[def_idx].strip():
                    def_idx -= 1
                header_line = source.splitlines()[def_idx].strip() if def_idx >= 0 else ""
                occ = 0
                if header_line:
                    target_matches = [i for i, ln in enumerate(stripped_lines) if ln.strip() == header_line]
                    if target_matches:
                        approx = _count_anchor_occurrence(source.splitlines(), def_idx, header_line)
                        occ = min(approx, len(target_matches) - 1)
                entries.append(
                    {
                        "placement": "docstring",
                        "anchor": header_line,
                        "occurrence": occ,
                        "indent": indent,
                        "text": span.text,
                    }
                )
            continue

        if before_on_line.strip() != "" and after_on_line.strip() == "":
            anchor = before_on_line.strip()
            src_lines = source.splitlines()
            occ = _count_anchor_occurrence(src_lines, cur_line_idx, anchor)
            entries.append(
                {
                    "placement": "inline",
                    "anchor": anchor,
                    "occurrence": occ,
                    "indent": "",
                    "text": span.text,
                }
            )
            continue

        src_lines = source.splitlines()
        after_line_idx = cur_line_idx + span.text.count("\n") + 1
        found = _next_anchor_line(src_lines, after_line_idx)
        if found is None:
            entries.append(
                {
                    "placement": "file_end",
                    "anchor": "",
                    "occurrence": 0,
                    "indent": indent,
                    "text": span.text,
                }
            )
        else:
            anchor_idx, anchor_text = found
            occ = _count_anchor_occurrence(src_lines, anchor_idx, anchor_text)
            entries.append(
                {
                    "placement": "before",
                    "anchor": anchor_text,
                    "occurrence": occ,
                    "indent": indent,
                    "text": span.text,
                }
            )

    return entries

def _find_anchor_line(lines: list[str], anchor: str, occurrence: int) -> int | None:
    seen = 0
    for idx, line in enumerate(lines):
        if line.strip() == anchor:
            if seen == occurrence:
                return idx
            seen += 1
    return None

def _norm_text(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.strip().splitlines())

def apply_comments(source: str, ext: str, entries: list[CommentEntry]) -> tuple[str, list[str]]:
    if not entries:
        return source, []

    trailing_newline = source.endswith("\n")
    lines = source.splitlines()
    unmatched: list[str] = []

    def _already_present(target_lines: list[str], text: str) -> bool:
        needle = _norm_text(text)
        joined = _norm_text("\n".join(target_lines))
        return needle in joined

    for entry in entries:
        placement = entry.get("placement", "before")
        anchor = entry.get("anchor", "")
        occurrence = int(entry.get("occurrence", 0))
        indent = entry.get("indent", "")
        text = entry.get("text", "")
        if not text:
            continue

        if placement == "module_top":
            insert_at = 1 if lines and lines[0].startswith("#!") else 0
            window = lines[insert_at : insert_at + text.count("\n") + 3]
            if _already_present(window, text):
                continue
            comment_lines = text.splitlines()
            if insert_at < len(lines) and lines[insert_at].strip() != "":
                comment_lines.append("")
            lines[insert_at:insert_at] = comment_lines
            continue

        if placement == "file_end":
            window = lines[max(0, len(lines) - text.count("\n") - 3) :]
            if _already_present(window, text):
                continue
            if lines and lines[-1].strip() != "":
                lines.append("")
            lines.extend(text.splitlines())
            continue

        target_idx = _find_anchor_line(lines, anchor, occurrence)
        if target_idx is None:
            unmatched.append(f"{placement}:{anchor}#{occurrence}")
            continue

        if placement == "inline":
            if text.strip() in lines[target_idx]:
                continue
            lines[target_idx] = f"{lines[target_idx]}  {text}" if ext == ".py" else f"{lines[target_idx]} {text}"
            continue

        if placement == "before":
            start_check = max(0, target_idx - text.count("\n") - 2)
            if _already_present(lines[start_check:target_idx], text):
                continue
            actual_indent = indent
            if not actual_indent:
                raw = lines[target_idx]
                actual_indent = raw[: len(raw) - len(raw.lstrip())]
            comment_lines = [
                (actual_indent + ln) if ln.strip() else ""
                for ln in text.splitlines()
            ]
            lines[target_idx:target_idx] = comment_lines
            continue

        if placement == "docstring" and ext == ".py":
            insert_idx = target_idx + 1
            if lines[target_idx].rstrip().endswith(":"):
                pass
            else:
                while insert_idx < len(lines) and not lines[insert_idx].rstrip().endswith(":"):
                    insert_idx += 1
                insert_idx += 1
            window = lines[insert_idx : insert_idx + text.count("\n") + 2]
            if _already_present(window, text):
                continue
            base_indent = lines[target_idx][: len(lines[target_idx]) - len(lines[target_idx].lstrip())]
            doc_indent = indent or (base_indent + "    ")
            doc_lines = text.splitlines()
            formatted = [
                (doc_indent + ln) if i == 0 else (doc_indent + ln.lstrip() if ln.strip() else "")
                for i, ln in enumerate(doc_lines)
            ]
            if insert_idx < len(lines) and lines[insert_idx].strip() == "pass":
                lines[insert_idx : insert_idx + 1] = formatted
            else:
                lines[insert_idx:insert_idx] = formatted
            continue

    result = "\n".join(lines)
    if trailing_newline or (result and not result.endswith("\n")):
        result += "\n"
    return result, unmatched

def read_state(root: Path) -> str:
    state_path = root / STATE_FILE
    if not state_path.exists():
        return "agent"
    data = json.loads(state_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return "agent"
    mode = data.get("mode", "agent")
    return mode if isinstance(mode, str) and mode in ("agent", "human") else "agent"

def write_state(root: Path, mode: str) -> None:
    state_path = root / STATE_FILE
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps({"mode": mode}, indent=2) + "\n", encoding="utf-8")

def read_bank(root: Path) -> dict[str, list[CommentEntry]]:
    bank_path = root / BANK_FILE
    if not bank_path.exists():
        return {}
    raw = json.loads(bank_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Expected object in {BANK_FILE}")
    result: dict[str, list[CommentEntry]] = {}
    for key, value in raw.items():
        if isinstance(key, str) and isinstance(value, list):
            result[key] = value
    return result

def write_bank(root: Path, bank: dict[str, list[CommentEntry]]) -> None:
    bank_path = root / BANK_FILE
    bank_path.parent.mkdir(parents=True, exist_ok=True)
    bank_path.write_text(json.dumps(bank, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

# Harvest only when transitioning out of human mode so repeated agent runs never clear the bank.
def switch_to_agent(root: Path) -> int:
    current = read_state(root)
    files = iter_tracked_files(root)
    bank = read_bank(root)

    if current == "human":
        harvested: dict[str, list[CommentEntry]] = {}
        for path in files:
            rel = path.relative_to(root).as_posix()
            source = path.read_text(encoding="utf-8")
            entries = harvest_comments(source, path.suffix)
            if entries:
                harvested[rel] = entries
        if harvested:
            for rel, entries in harvested.items():
                if rel not in bank or not bank[rel]:
                    bank[rel] = entries
            write_bank(root, bank)

    changed = 0
    for path in files:
        source = path.read_text(encoding="utf-8")
        cleaned = strip_comments(source, path.suffix)
        if path.suffix == ".py":
            ast.parse(cleaned, filename=str(path))
        if cleaned != source:
            path.write_text(cleaned, encoding="utf-8")
            changed += 1

    write_state(root, "agent")
    print(f"Switched to agent mode ({changed} files stripped, {len(files)} tracked).")
    return 0

def switch_to_human(root: Path) -> int:
    files = iter_tracked_files(root)
    bank = read_bank(root)
    changed = 0
    unmatched_all: list[str] = []

    for path in files:
        rel = path.relative_to(root).as_posix()
        entries = bank.get(rel, [])
        if not entries:
            continue
        source = path.read_text(encoding="utf-8")
        updated, unmatched = apply_comments(source, path.suffix, entries)
        if unmatched:
            unmatched_all.extend(f"{rel}: {item}" for item in unmatched)
        if path.suffix == ".py":
            ast.parse(updated, filename=str(path))
        if updated != source:
            path.write_text(updated, encoding="utf-8")
            changed += 1

    write_state(root, "human")
    if unmatched_all:
        print("Unmatched comment anchors:")
        for item in unmatched_all:
            print(f"  - {item}")
        return 1
    print(f"Switched to human mode ({changed} files annotated, {len(files)} tracked).")
    return 0

def check_mode(root: Path, expected: str) -> int:
    files = iter_tracked_files(root)
    state = read_state(root)
    bank = read_bank(root)
    errors: list[str] = []

    if state != expected:
        errors.append(f"State file reports '{state}', expected '{expected}'.")

    for path in files:
        rel = path.relative_to(root).as_posix()
        source = path.read_text(encoding="utf-8")
        if path.suffix == ".py":
            try:
                ast.parse(source, filename=rel)
            except SyntaxError as exc:
                errors.append(f"{rel}: syntax error: {exc}")
                continue

        spans = scan_comments(source, path.suffix)
        if expected == "agent":
            if spans:
                errors.append(f"{rel}: found {len(spans)} prose comment(s)/docstring(s) in agent mode.")
        else:
            entries = bank.get(rel, [])
            for entry in entries:
                needle = _norm_text(entry.get("text", ""))
                if needle and needle not in _norm_text(source):
                    errors.append(f"{rel}: missing banked comment: {needle.splitlines()[0][:60]}")

    if expected == "human" and not any(bank.values()):
        errors.append("Human comment bank is empty.")

    if errors:
        print(f"Mode check FAILED ({expected}):")
        for err in errors:
            print(f"  - {err}")
        return 1

    print(f"Mode check PASSED ({expected}): {len(files)} tracked files verified.")
    return 0

def print_status(root: Path) -> int:
    files = iter_tracked_files(root)
    state = read_state(root)
    bank = read_bank(root)
    print(f"Active mode: {state}")
    print(f"Tracked files: {len(files)}")
    total_live = 0
    total_bank = sum(len(v) for v in bank.values())
    for path in files:
        rel = path.relative_to(root).as_posix()
        spans = scan_comments(path.read_text(encoding="utf-8"), path.suffix)
        total_live += len(spans)
        if spans or bank.get(rel):
            print(f"  - {rel}: live={len(spans)}, banked={len(bank.get(rel, []))}")
    print(f"Total comments: live={total_live}, banked={total_bank}")
    return 0

# Validate strip/restore round-trip and Python AST integrity purely in memory without touching disk.
def verify_roundtrip(root: Path) -> int:
    files = iter_tracked_files(root)
    state = read_state(root)
    bank = read_bank(root)
    errors: list[str] = []

    for path in files:
        rel = path.relative_to(root).as_posix()
        source = path.read_text(encoding="utf-8")
        entries = bank.get(rel, [])
        if path.suffix == ".py":
            try:
                ast.parse(source, filename=rel)
            except SyntaxError as exc:
                errors.append(f"{rel}: source syntax error: {exc}")
                continue

        if state == "human":
            stripped = strip_comments(source, path.suffix)
            if path.suffix == ".py":
                try:
                    ast.parse(stripped, filename=rel)
                except SyntaxError as exc:
                    errors.append(f"{rel}: stripped syntax error: {exc}")
                    continue
            if scan_comments(stripped, path.suffix):
                errors.append(f"{rel}: unpreserved comment remained after strip")
                continue
            restored, unmatched = apply_comments(stripped, path.suffix, entries)
            if unmatched:
                errors.append(f"{rel}: unmatched anchor(s): {', '.join(unmatched)}")
                continue
            if path.suffix == ".py":
                try:
                    ast.parse(restored, filename=rel)
                except SyntaxError as exc:
                    errors.append(f"{rel}: restored syntax error: {exc}")
                    continue
            if strip_comments(restored, path.suffix) != stripped:
                errors.append(f"{rel}: round-trip code mismatch after restore+strip")
                continue
            for entry in entries:
                needle = _norm_text(entry.get("text", ""))
                if needle and needle not in _norm_text(restored):
                    errors.append(f"{rel}: missing comment after round-trip: {needle.splitlines()[0][:60]}")
        else:
            restored, unmatched = apply_comments(source, path.suffix, entries)
            if unmatched:
                errors.append(f"{rel}: unmatched anchor(s): {', '.join(unmatched)}")
                continue
            if path.suffix == ".py":
                try:
                    ast.parse(restored, filename=rel)
                except SyntaxError as exc:
                    errors.append(f"{rel}: restored syntax error: {exc}")
                    continue
            restripped = strip_comments(restored, path.suffix)
            if scan_comments(restripped, path.suffix):
                errors.append(f"{rel}: unpreserved comment remained after restore+strip")
                continue
            if restripped != source:
                errors.append(f"{rel}: round-trip code mismatch after restore+strip")
                continue
            for entry in entries:
                needle = _norm_text(entry.get("text", ""))
                if needle and needle not in _norm_text(restored):
                    errors.append(f"{rel}: missing comment after round-trip: {needle.splitlines()[0][:60]}")

    if errors:
        print("Round-trip verification FAILED:")
        for err in errors:
            print(f"  - {err}")
        return 1

    print(f"Round-trip verification PASSED ({state}): {len(files)} tracked files verified.")
    return 0

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="code_mode")
    parser.add_argument("--root", type=Path, default=ROOT)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("agent")
    sub.add_parser("human")
    sub.add_parser("status")
    sub.add_parser("verify-roundtrip")
    check_parser = sub.add_parser("check")
    check_parser.add_argument("--mode", choices=("agent", "human"), required=True)

    args = parser.parse_args(argv)
    root = args.root.resolve()

    if args.command == "agent":
        return switch_to_agent(root)
    if args.command == "human":
        return switch_to_human(root)
    if args.command == "status":
        return print_status(root)
    if args.command == "verify-roundtrip":
        return verify_roundtrip(root)
    if args.command == "check":
        return check_mode(root, args.mode)
    return 1

if __name__ == "__main__":
    sys.exit(main())
