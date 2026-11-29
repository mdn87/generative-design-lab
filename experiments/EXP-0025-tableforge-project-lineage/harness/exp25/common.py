"""Shared paths, hashing and durable file writes for the EXP-0025 coordinator harness."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import time
from pathlib import Path

HARNESS = Path(__file__).resolve().parents[1]
STUDY = HARNESS.parent
ROOT = STUDY.parents[1]

LAB_START = "7022e04fff4b24affdca541c9bd2136ae1aaaafc"
TABLEFORGE_REV = "ed35a0b09b42d91dfebace2f3fa30c54aeb0f6a8"
RELAY = "fixtures/recipes/relay-v1"


def env_path(name: str, default: Path) -> Path:
    value = os.environ.get(name)
    return Path(value) if value else default


def private_root() -> Path:
    """Coordinator-only material. Never copied into a team workspace."""
    return env_path("EXP25_PRIVATE", ROOT / ".vol" / "exp25")


def team_root() -> Path:
    """Team clones live outside MyDocs so no coordinator file sits above them."""
    return env_path("EXP25_TEAMS", Path.home() / ".cache" / "generative-design-lab" / "exp25")


def meter_root() -> Path:
    """Private Tuan stores, kept apart from the coordinator folder the teams must not see."""
    base = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share"))
    return env_path("EXP25_METERS", base / "Lugos" / "tuan-exp25")


def tableforge_root() -> Path:
    return env_path("EXP25_TABLEFORGE", ROOT.parent / "tableforge")


def utcnow() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def canonical(value) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def load_json(path: Path):
    return json.loads(Path(path).read_bytes())


def write_bytes_atomic(path: Path, data: bytes) -> None:
    """Write through a unique temporary file; retry a rename Windows briefly refuses."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{os.getpid()}.{time.monotonic_ns()}.tmp")
    with temp.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    for attempt in range(40):
        try:
            os.replace(temp, path)
            return
        except PermissionError:
            if attempt == 39:
                temp.unlink(missing_ok=True)
                raise
            time.sleep(0.025)


def write_json(path: Path, value) -> None:
    write_bytes_atomic(path, canonical(value))


def write_new_json(path: Path, value) -> None:
    """Create an immutable record; refuse to replace an existing one."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(canonical(value))


def append_jsonl(path: Path, value) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("ab") as stream:
        stream.write(json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8") + b"\n")


def read_jsonl(path: Path) -> list:
    path = Path(path)
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_bytes().splitlines() if line.strip()]


def png_size(data: bytes):
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        return None
    return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
