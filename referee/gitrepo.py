"""Read-only access to a local clone through git plumbing. Everything is read at HEAD or from a blob id, so the
working tree's state does not change a result."""
from __future__ import annotations

import subprocess
from functools import lru_cache
from pathlib import Path


class Repo:
    def __init__(self, path: str | Path):
        self.path = Path(path).resolve()
        self.name = self.path.name

    def _git(self, *args: str) -> str | None:
        try:
            out = subprocess.run(["git", "-C", str(self.path), *args], capture_output=True, check=True)
        except (subprocess.CalledProcessError, FileNotFoundError):
            return None
        return out.stdout.decode("utf-8", errors="replace")

    @lru_cache(maxsize=None)
    def head(self) -> str:
        return (self._git("rev-parse", "--short", "HEAD") or "").strip()

    @lru_cache(maxsize=None)
    def files(self) -> tuple[str, ...]:
        out = self._git("ls-tree", "-r", "--name-only", "HEAD") or ""
        return tuple(sorted(p for p in out.splitlines() if p))

    @lru_cache(maxsize=None)
    def dirs(self) -> frozenset[str]:
        found: set[str] = {""}
        for p in self.files():
            parts = p.split("/")[:-1]
            for i in range(1, len(parts) + 1):
                found.add("/".join(parts[:i]))
        return frozenset(found)

    def exists(self, path: str) -> bool:
        return path in self.files()

    @lru_cache(maxsize=None)
    def read(self, path: str) -> str | None:
        """A file's text at HEAD, or None."""
        if not self.exists(path):
            return None
        return self._git("show", f"HEAD:{path}")

    @lru_cache(maxsize=None)
    def blob(self, blob_id: str) -> str | None:
        return self._git("cat-file", "-p", blob_id)

    @lru_cache(maxsize=None)
    def head_blob(self, path: str) -> str | None:
        out = self._git("rev-parse", f"HEAD:{path}")
        return out.strip() if out else None

    def glob(self, prefix: str, suffix: str = "") -> list[str]:
        return [p for p in self.files() if p.startswith(prefix) and p.endswith(suffix)]
