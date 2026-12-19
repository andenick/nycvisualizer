"""The one place that resolves the pipeline's file locations (Portable Paths Standard, section 2).

Precedence, highest first: command-line value, environment variable, ``.env`` in the repository
root (the real environment wins), the committed ``portable_paths.toml`` (``[paths]`` table), then a
neutral default inside the repository.  The repository root comes from this file's location, never
from the working directory.  The pipeline scripts under ``pipeline/`` and the backend read the same
variable names directly from the environment; this module documents the defaults in one place.
"""
from __future__ import annotations

import os
import re
import tomllib
from pathlib import Path
from typing import Mapping, Optional

REPO_ROOT = Path(__file__).resolve().parent


class MissingPathError(RuntimeError):
    """A required root is not set or does not exist."""


def parse_env_text(text: str) -> dict[str, str]:
    """Parse simple KEY=VALUE lines (``export`` prefix, quotes and # comment lines allowed)."""
    out: dict[str, str] = {}
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        key, _, value = s.partition("=")
        key = re.sub(r"^export\s+", "", key.strip())
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        out[key] = value
    return out


def _dotenv() -> Mapping[str, str]:
    p = REPO_ROOT / ".env"
    return parse_env_text(p.read_text(encoding="utf-8")) if p.is_file() else {}


def _config() -> Mapping[str, str]:
    p = REPO_ROOT / "portable_paths.toml"
    if not p.is_file():
        return {}
    return {k: str(v) for k, v in tomllib.loads(p.read_text(encoding="utf-8")).get("paths", {}).items()}


def _anchor(value: str) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else REPO_ROOT / path


def resolve(name: str, default: Optional[str] = None, cli: Optional[str] = None) -> Optional[Path]:
    """Return the location for ``name`` following the precedence above, or None when nothing is set."""
    if cli:
        return Path(cli).expanduser()
    if os.environ.get(name):
        return Path(os.environ[name]).expanduser()
    dotenv = _dotenv()
    if dotenv.get(name):
        return _anchor(dotenv[name])
    cfg = _config()
    if cfg.get(name):
        return _anchor(cfg[name])
    return _anchor(default) if default else None


def require(name: str, default: Optional[str] = None, cli: Optional[str] = None, must_exist: bool = True) -> Path:
    """Like ``resolve`` but fail loudly: name the variable to set and point to ``.env.example``."""
    path = resolve(name, default, cli)
    if path is None or (must_exist and not path.exists()):
        where = f" ({path})" if path is not None else ""
        raise MissingPathError(
            f"{name} is not set or does not exist{where}. Set the environment variable {name} "
            f"(see .env.example in the repository root), or pass it on the command line.")
    return path


# Roots used by the pipeline (the same variable names the pipeline scripts read).
PIPELINE_ROOT = resolve("NYCV_PIPELINE_ROOT", "pipeline")
ARCHIVE_ROOT = resolve("NYCV_ARCHIVE_ROOT", "pipeline/realtime/archive")
OUTPUTS_ROOT = resolve("NYCV_OUTPUTS_ROOT", "pipeline/outputs")

if __name__ == "__main__":
    print(f"REPO_ROOT     {REPO_ROOT}")
    print(f"PIPELINE_ROOT {PIPELINE_ROOT}")
    print(f"ARCHIVE_ROOT  {ARCHIVE_ROOT}")
    print(f"OUTPUTS_ROOT  {OUTPUTS_ROOT}")
