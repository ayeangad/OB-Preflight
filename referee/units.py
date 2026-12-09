"""Code units: the vendor's own adapter code from the PR, and each incumbent vendor's code at HEAD.

A unit is a set of top-level Python nodes from one module, owned by one vendor. In a one-file-per-vendor layout a
unit is the whole file; in a single shared module (OB-Code-WebSearch's harness/search.py) it is the classes,
functions and constants whose names carry the vendor's name.
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field

from .diffparse import FileDiff, apply_hunks
from .gitrepo import Repo
from .profiles import Profile


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


@dataclass
class Unit:
    owner: str
    path: str
    source: str
    nodes: list[ast.AST]
    tree: ast.Module
    origin: str                          # "pr" or "head"
    diff_stem: str = ""
    diff_lines: dict[int, int] = field(default_factory=dict)   # file line -> diff line (added lines only)
    consts: dict[str, tuple[object, int]] = field(default_factory=dict)

    @property
    def lines(self) -> list[str]:
        return self.source.splitlines()

    def text(self, line: int) -> str:
        ls = self.lines
        return ls[line - 1].strip() if 0 < line <= len(ls) else ""

    def ref(self, line: int) -> dict[str, object]:
        out: dict[str, object] = {"path": f"{self.path}:{line}", "text": self.text(line)}
        if self.origin == "pr" and line in self.diff_lines:
            out["diff"] = f"{self.diff_stem}:{self.diff_lines[line]}"
        return out

    def walk(self):
        for node in self.nodes:
            yield from ast.walk(node)

    def functions(self):
        for node in self.walk():
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                yield node

    def imports(self) -> set[str]:
        """`module:name` for each from-import in the unit's module."""
        found = set()
        for node in ast.walk(self.tree):
            if isinstance(node, ast.ImportFrom):
                mod = ("." * node.level) + (node.module or "")
                for alias in node.names:
                    found.add(f"{mod}:{alias.name}")
        return found


def parse(source: str) -> ast.Module | None:
    try:
        return ast.parse(source)
    except SyntaxError:
        return None


def module_consts(tree: ast.Module) -> dict[str, tuple[object, int]]:
    out: dict[str, tuple[object, int]] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                out[node.targets[0].id] = (ast.literal_eval(node.value), node.lineno)
            except (ValueError, TypeError, SyntaxError, RecursionError):
                v = eval_num(node.value, {})
                if v is not None:
                    out[node.targets[0].id] = (v, node.lineno)
    return out


def eval_num(expr: ast.AST, consts: dict[str, tuple[object, int]]) -> float | None:
    if isinstance(expr, ast.Constant) and isinstance(expr.value, (int, float)) and not isinstance(expr.value, bool):
        return expr.value
    if isinstance(expr, ast.Name) and expr.id in consts and isinstance(consts[expr.id][0], (int, float)):
        return consts[expr.id][0]  # type: ignore[return-value]
    if isinstance(expr, ast.BinOp):
        a, b = eval_num(expr.left, consts), eval_num(expr.right, consts)
        if a is None or b is None:
            return None
        if isinstance(expr.op, ast.Mult):
            return a * b
        if isinstance(expr.op, ast.Add):
            return a + b
        if isinstance(expr.op, ast.Sub):
            return a - b
    return None


def name_of(node: ast.AST) -> str:
    if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
        return node.name
    if isinstance(node, ast.Assign):
        return " ".join(t.id for t in node.targets if isinstance(t, ast.Name))
    if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
        return node.target.id
    return ""


def vendor_tokens(repo: Repo, profile: Profile) -> list[str]:
    """Known vendor names in a repo, longest first: tools/<tool>.yaml stems and adapter file stems."""
    names = {p.split("/")[-1].rsplit(".", 1)[0] for p in repo.glob("tools/", ".yaml")}
    for prefix in profile.adapters:
        names |= {p.split("/")[-1].rsplit(".", 1)[0] for p in repo.glob(prefix, ".py")}
    names = {norm(n) for n in names} - {"readme", "init", "common", "", "none", "modelonly", "base"}
    return sorted(names, key=lambda n: (-len(n), n))


def owner_of(name: str, tokens: list[str]) -> str | None:
    key = norm(name)
    for tok in tokens:
        if len(tok) >= 3 and tok in key:
            return tok
        if len(tok) < 3 and key.startswith(tok):
            return tok
    return None


def head_units(repo: Repo, profile: Profile, exclude_owner: str) -> list[Unit]:
    """Incumbent units at HEAD, one per vendor, excluding the vendor under review."""
    units: list[Unit] = []
    tokens = vendor_tokens(repo, profile)
    if profile.monolith and repo.exists(profile.monolith):
        src = repo.read(profile.monolith) or ""
        tree = parse(src)
        if tree:
            groups: dict[str, list[ast.AST]] = {}
            for node in tree.body:
                owner = owner_of(name_of(node), tokens)
                if owner and owner != exclude_owner:
                    groups.setdefault(owner, []).append(node)
            consts = module_consts(tree)
            for owner, nodes in sorted(groups.items()):
                units.append(Unit(owner, profile.monolith, src, nodes, tree, "head", consts=consts))
    for prefix in profile.adapters:
        for path in repo.glob(prefix, ".py"):
            fname = path.split("/")[-1]
            if fname in profile.shared_ignore or "/" in path[len(prefix):]:
                continue
            owner = norm(fname[:-3])
            if exclude_owner and exclude_owner in owner:
                continue
            src = repo.read(path) or ""
            tree = parse(src)
            if tree:
                units.append(Unit(owner, path, src, list(tree.body), tree, "head", consts=module_consts(tree)))
    return units


def pr_units(repo: Repo, profile: Profile, files: list[FileDiff], vendor: str, diff_stem: str) -> list[Unit]:
    """The vendor's own Python code in the PR: new adapter files, and in a shared module the new top-level nodes."""
    units: list[Unit] = []
    for fd in files:
        if not fd.path.endswith(".py") or fd.is_deleted:
            continue
        is_test = any(fd.path.startswith(t) for t in profile.tests) or "/tests/" in fd.path or "test_" in fd.path
        if is_test:
            continue
        if fd.is_new:
            src = fd.new_text()
            tree = parse(src)
            if tree is None:
                continue
            if vendor in norm(fd.path) or any(fd.path.startswith(p) for p in profile.adapters):
                dl = {ln.new_line: ln.diff_line for ln in fd.added() if ln.new_line}
                units.append(Unit(vendor, fd.path, src, list(tree.body), tree, "pr", diff_stem, dl, module_consts(tree)))
            continue
        base = repo.blob(fd.base_blob) if fd.base_blob else repo.read(fd.path)
        if base is None:
            continue
        post = apply_hunks(base, fd)
        tree = parse(post)
        if tree is None:
            continue
        added = {ln.new_line: ln.diff_line for ln in fd.added() if ln.new_line}
        own = []
        for node in tree.body:
            span = range(node.lineno, (node.end_lineno or node.lineno) + 1)
            if all(n in added for n in span) and not isinstance(node, (ast.Import, ast.ImportFrom, ast.Expr)):
                own.append(node)
        if own:
            units.append(Unit(vendor, fd.path, post, own, tree, "pr", diff_stem, added, module_consts(tree)))
    return units


def enclosing(tree: ast.Module, line: int) -> list[ast.AST]:
    """Chain of class/function nodes (outermost first) and the top-level statement that contain a line."""
    chain: list[ast.AST] = []

    def visit(body):
        for node in body:
            end = getattr(node, "end_lineno", None) or getattr(node, "lineno", 0)
            start = getattr(node, "lineno", 0)
            decos = getattr(node, "decorator_list", None) or []
            if decos:
                start = min([start] + [d.lineno for d in decos])
            if start <= line <= end:
                chain.append(node)
                inner = getattr(node, "body", None)
                if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and inner:
                    visit(inner)
                return

    visit(tree.body)
    return chain
