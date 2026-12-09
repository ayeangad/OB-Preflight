"""Unified diff parsing with the diff file's own line numbers kept on every line.

Evidence everywhere in referee is `<diff stem>:<line>`, where <line> is the 1-based line of the .diff file
(the numbering `cat -n` shows), plus `<path>:<line>` in the pre- or post-image of the file.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

_HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(.*)$")


@dataclass
class DLine:
    kind: str            # ' ', '+', '-'
    text: str
    diff_line: int       # 1-based line in the .diff file
    old_line: int | None
    new_line: int | None


@dataclass
class Hunk:
    old_start: int
    new_start: int
    header: str
    diff_line: int
    lines: list[DLine] = field(default_factory=list)


@dataclass
class FileDiff:
    old_path: str | None
    new_path: str | None
    base_blob: str | None
    new_blob: str | None
    diff_line: int
    hunks: list[Hunk] = field(default_factory=list)

    @property
    def path(self) -> str:
        return self.new_path or self.old_path or ""

    @property
    def is_new(self) -> bool:
        return self.old_path is None

    @property
    def is_deleted(self) -> bool:
        return self.new_path is None

    def changed(self) -> list[DLine]:
        return [ln for h in self.hunks for ln in h.lines if ln.kind in "+-"]

    def added(self) -> list[DLine]:
        return [ln for h in self.hunks for ln in h.lines if ln.kind == "+"]

    def new_text(self) -> str:
        """The full content of a new file."""
        return "".join(ln.text + "\n" for ln in self.added())


def parse_diff(text: str) -> list[FileDiff]:
    files: list[FileDiff] = []
    cur: FileDiff | None = None
    hunk: Hunk | None = None
    old_no = new_no = 0
    for i, raw in enumerate(text.splitlines(), start=1):
        if raw.startswith("diff --git "):
            m = re.match(r"diff --git a/(.*) b/(.*)$", raw)
            cur = FileDiff(m.group(1) if m else None, m.group(2) if m else None, None, None, i)
            files.append(cur)
            hunk = None
            continue
        if cur is None:
            continue
        if hunk is None:  # file header lines come before the first hunk
            if raw.startswith("index "):
                m = re.match(r"index ([0-9a-f]+)\.\.([0-9a-f]+)", raw)
                if m:
                    cur.base_blob = None if set(m.group(1)) == {"0"} else m.group(1)
                    cur.new_blob = None if set(m.group(2)) == {"0"} else m.group(2)
                continue
            if raw.startswith("new file mode"):
                cur.old_path = None
                continue
            if raw.startswith("deleted file mode"):
                cur.new_path = None
                continue
            if raw.startswith("--- "):
                if raw.strip() == "--- /dev/null":
                    cur.old_path = None
                continue
            if raw.startswith("+++ "):
                if raw.strip() == "+++ /dev/null":
                    cur.new_path = None
                continue
        m = _HUNK.match(raw)
        if m:
            hunk = Hunk(int(m.group(1)), int(m.group(3)), m.group(5).strip(), i)
            cur.hunks.append(hunk)
            old_no, new_no = int(m.group(1)), int(m.group(3))
            continue
        if hunk is None:
            continue
        if raw.startswith("\\"):
            continue
        kind = raw[:1] if raw else " "
        body = raw[1:]
        if kind == "+":
            hunk.lines.append(DLine("+", body, i, None, new_no))
            new_no += 1
        elif kind == "-":
            hunk.lines.append(DLine("-", body, i, old_no, None))
            old_no += 1
        else:
            hunk.lines.append(DLine(" ", body, i, old_no, new_no))
            old_no += 1
            new_no += 1
    return files


def apply_hunks(base: str, fd: FileDiff) -> str:
    """Post-image of a modified file: the base blob with the hunks applied by line number."""
    old = base.splitlines()
    out: list[str] = []
    pos = 0  # 0-based index into old
    for h in fd.hunks:
        start = max(h.old_start - 1, 0) if any(ln.kind != "+" for ln in h.lines) else h.old_start
        out.extend(old[pos:start])
        pos = start
        for ln in h.lines:
            if ln.kind == " ":
                out.append(old[pos] if pos < len(old) else ln.text)
                pos += 1
            elif ln.kind == "-":
                pos += 1
            else:
                out.append(ln.text)
    out.extend(old[pos:])
    return "\n".join(out) + "\n"
