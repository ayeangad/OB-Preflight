"""Check 1, scope: which changed lines are the vendor's own, and which touch shared code or another vendor's arm."""
from __future__ import annotations

import ast
import re

from .diffparse import DLine, FileDiff, apply_hunks
from .findings import Finding, make
from .gitrepo import Repo
from .profiles import Profile
from .units import enclosing, name_of, norm, owner_of, parse, vendor_tokens

ROSTER_DOCS = ("README.md", "AGENTS.md", "STATUS.md")


def mentions(text: str, vendor: str, own_names: set[str]) -> bool:
    if vendor and vendor in norm(text):
        if len(vendor) > 6:
            return True
        # short or common names ("string"): require a word match or an identifier the PR itself added
        if re.search(rf"(?i)(?<![a-z]){re.escape(vendor)}(?![a-z])", text) or any(n in text for n in own_names):
            return True
    return any(n in text for n in own_names if len(n) > 4)


def _toks(text: str) -> set[str]:
    return set(re.findall(r"\w+", text))


def is_own_line(ln: DLine, fd: FileDiff, vendor: str, own_names: set[str]) -> bool:
    """Names the vendor, or is the removed half of a line the PR re-adds with the vendor appended."""
    if mentions(ln.text, vendor, own_names):
        return True
    if ln.kind == "-":
        for h in fd.hunks:
            if ln in h.lines:
                return any(o.kind == "+" and mentions(o.text, vendor, own_names) and _toks(ln.text) <= _toks(o.text)
                           for o in h.lines)
    return False


def own_file(path: str, vendor: str, profile: Profile) -> bool:
    stem = norm(path.split("/")[-1].rsplit(".", 1)[0])
    return vendor in stem


def _is_test(path: str, profile: Profile) -> bool:
    return any(path.startswith(t) for t in profile.tests) or "/tests/" in path or path.split("/")[-1].startswith("test_")


def _scope_label(chain: list[ast.AST]) -> str:
    return ".".join(name_of(n) for n in chain if name_of(n)) or "<module>"


def _content_precedent(repo: Repo, profile: Profile, line: DLine, rival: str) -> list[dict]:
    """For an edit inside another arm: the same construct in a third arm's code at HEAD (context only)."""
    m = re.search(r"\[:\s*(\d+)\s*\]", line.text)
    if not m or not profile.monolith:
        return []
    src = repo.read(profile.monolith) or ""
    tree = parse(src)
    tokens = vendor_tokens(repo, profile)
    refs = []
    for i, text in enumerate(src.splitlines(), start=1):
        if f"[:{m.group(1)}]" in text.replace(" ", ""):
            chain = enclosing(tree, i) if tree else []
            owner = owner_of(_scope_label(chain), tokens) if chain else None
            if owner and owner != rival:
                refs.append({"path": f"{profile.monolith}:{i}", "text": text.strip(), "owner": owner})
    return refs


def check_scope(repo: Repo, profile: Profile, files: list[FileDiff], vendor: str, stem: str,
                own_names: set[str]) -> tuple[list[Finding], list[dict]]:
    findings: list[Finding] = []
    table: list[dict] = []
    tokens = [t for t in vendor_tokens(repo, profile) if t != vendor]
    for fd in files:
        path = fd.path
        row = {"file": path, "status": "new" if fd.is_new else ("deleted" if fd.is_deleted else "modified"),
               "class": None, "diff": f"{stem}:{fd.diff_line}"}
        table.append(row)
        if fd.is_new:
            if own_file(path, vendor, profile):
                row["class"] = "own (new vendor file)"
            elif _is_test(path, profile) and mentions(fd.new_text(), vendor, own_names):
                row["class"] = "own (new test)"
            else:
                row["class"] = "new shared file"
                findings.append(make("scope.new_shared_file", "medium",
                                     f"New file {path} is not named for {vendor}",
                                     "A new file outside the vendor's own module, yaml and tests.",
                                     [{"diff": f"{stem}:{fd.diff_line}", "path": path}]))
            continue
        if path == ".env.example":
            row["class"] = "own (env key)" if all(is_own_line(l, fd, vendor, own_names) or not l.text.strip()
                                                  or l.text.lstrip().startswith("#") for l in fd.changed()) else "shared"
            continue
        if path.endswith(".py"):
            row["class"] = _python_scope(repo, profile, fd, vendor, stem, own_names, tokens, findings)
            continue
        # docs and config: lines that name the vendor are roster lines; others are edits to shared text
        other = [l for l in fd.changed() if not is_own_line(l, fd, vendor, own_names) and l.text.strip()]
        numeric_only = [l for l in other if _numeric_twin(l, fd)]
        rest = [l for l in other if l not in numeric_only]
        if not rest:
            row["class"] = "own (roster/doc lines)" + (" + counts" if numeric_only else "")
            continue
        row["class"] = "shared doc edit"
        rivals = sorted({t for l in rest for t in tokens if len(t) >= 4 and t in norm(l.text)})
        findings.append(make(
            "scope.shared_doc_edit", "low",
            f"{path}: {len(rest)} changed line(s) that do not name {vendor}",
            "Edits to shared documentation or configuration that are not roster lines for this vendor"
            + (f"; the lines name {', '.join(rivals)}" if rivals else "") + ".",
            [{"diff": f"{stem}:{l.diff_line}", "path": f"{path}:{l.new_line or l.old_line}",
              "text": f"{l.kind}{l.text.strip()[:160]}"} for l in rest[:6]]))
    return findings, table


def _numeric_twin(line: DLine, fd: FileDiff) -> bool:
    """A changed line whose only difference from its -/+ partner in the same hunk is numbers (a tool count)."""
    strip = re.sub(r"\d+", "#", line.text)
    for h in fd.hunks:
        if line in h.lines:
            for other in h.lines:
                if other is not line and other.kind in "+-" and other.kind != line.kind \
                        and re.sub(r"\d+", "#", other.text) == strip:
                    return True
    return False


def _python_scope(repo: Repo, profile: Profile, fd: FileDiff, vendor: str, stem: str, own_names: set[str],
                  tokens: list[str], findings: list[Finding]) -> str:
    base = repo.blob(fd.base_blob) if fd.base_blob else repo.read(fd.path)
    if base is None:
        return "unresolved (base blob missing)"
    post = apply_hunks(base, fd)
    base_tree, post_tree = parse(base), parse(post)
    test_file = _is_test(fd.path, profile)
    classes: set[str] = set()
    rival_hits: dict[str, list[DLine]] = {}
    shared_hits: dict[str, list[DLine]] = {}
    gated_hits: dict[str, list[DLine]] = {}
    for h in fd.hunks:
        for ln in h.lines:
            if ln.kind == " ":
                continue
            tree, no = (post_tree, ln.new_line) if ln.kind == "+" else (base_tree, ln.old_line)
            chain = enclosing(tree, no) if tree and no else []
            label = _scope_label(chain)
            names_vendor = is_own_line(ln, fd, vendor, own_names)
            top = chain[0] if chain else None
            is_doc = (isinstance(top, ast.Expr) and isinstance(getattr(top, "value", None), ast.Constant)) \
                or ln.text.strip().startswith("#") or (chain and _in_docstring(chain[-1], no))
            if not ln.text.strip():
                continue
            if chain and ln.kind == "+" and all(n in {x.new_line for x in fd.added()}
                                                for n in range(top.lineno, (top.end_lineno or top.lineno) + 1)):
                classes.add("own (new code)")
                continue
            if names_vendor:
                if label != "<module>" and owner_of(label, [vendor]) is None and isinstance(top, (ast.FunctionDef, ast.ClassDef)) \
                        and not isinstance(top, ast.Assign) and not test_file and not is_doc:
                    gated_hits.setdefault(label, []).append(ln)
                    classes.add("vendor branch in shared code")
                else:
                    classes.add("own (registry/roster)")
                continue
            if is_doc:
                classes.add("docstring/comment")
                continue
            owner = owner_of(label, tokens) if label != "<module>" else None
            if owner and not test_file:
                rival_hits.setdefault(f"{owner}|{label}", []).append(ln)
                classes.add("RIVAL ARM")
            elif test_file:
                classes.add("shared test edit")
                shared_hits.setdefault(label, []).append(ln)
            else:
                shared_hits.setdefault(label, []).append(ln)
                classes.add("shared code")
    for key, lines in sorted(rival_hits.items()):
        owner, label = key.split("|", 1)
        related = []
        for ln in lines:
            related += _content_precedent(repo, profile, ln, owner)
        f = make("scope.rival_arm_edit", "high",
                 f"Edits {owner}'s arm ({label}) in shared file {fd.path}",
                 f"A {vendor} PR changes code that runs only for {owner}. Nothing in the changed lines names {vendor}.",
                 [{"diff": f"{stem}:{l.diff_line}", "path": f"{fd.path}:{l.new_line or l.old_line}",
                   "text": f"{l.kind}{l.text.strip()}"} for l in lines])
        f.precedent = {"found": False, "how": "a vendor PR editing another vendor's arm has no incumbent analogue; "
                                              "searched the same construct in third arms for context",
                       "refs": [], "related_construct": related}
        findings.append(f)
    for label, lines in sorted(gated_hits.items()):
        f = make("scope.vendor_branch_in_shared", "medium",
                 f"Adds a {vendor}-specific branch inside shared {label} ({fd.path})",
                 "Shared logic gains a special case for this vendor; it changes how this vendor's results are scored "
                 "or classified.",
                 [{"diff": f"{stem}:{l.diff_line}", "path": f"{fd.path}:{l.new_line or l.old_line}",
                   "text": f"{l.kind}{l.text.strip()}"} for l in lines])
        f.precedent = _gated_precedent(repo, fd.path, label, tokens)
        findings.append(f)
    for label, lines in sorted(shared_hits.items()):
        sev = "low" if test_file else "medium"
        findings.append(make("scope.shared_code_edit", sev,
                             f"Changes shared code in {fd.path} ({label}) without naming {vendor}",
                             "Changed lines outside the vendor's own code that are not a registration of this vendor.",
                             [{"diff": f"{stem}:{l.diff_line}", "path": f"{fd.path}:{l.new_line or l.old_line}",
                               "text": f"{l.kind}{l.text.strip()}"} for l in lines[:8]]))
    return ", ".join(sorted(classes)) or "no code change"


def _in_docstring(node: ast.AST, line: int | None) -> bool:
    body = getattr(node, "body", None)
    if not body or line is None:
        return False
    first = body[0]
    return isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str) \
        and first.lineno <= line <= (first.end_lineno or first.lineno)


def _gated_precedent(repo: Repo, path: str, label: str, tokens: list[str]) -> dict:
    """Does the same shared function at HEAD already special-case an incumbent vendor?"""
    src = repo.read(path) or ""
    tree = parse(src)
    refs = []
    if tree:
        func = label.split(".")[-1]
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == func:
                for sub in ast.walk(node):
                    if isinstance(sub, ast.If):
                        seg = ast.get_source_segment(src, sub.test) or ""
                        who = owner_of(seg, tokens)
                        if who:
                            refs.append({"path": f"{path}:{sub.lineno}", "text": seg.strip()[:160], "owner": who})
    return {"found": bool(refs), "refs": refs,
            "how": f"if-branches naming an incumbent vendor inside {label} at HEAD"}
