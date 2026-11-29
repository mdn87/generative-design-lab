"""Launch and resume a lead's native Claude Code session with identical settings for every lane."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
import uuid
from pathlib import Path

from .common import load_json, read_jsonl, sha256_bytes, sha256_file, utcnow, write_json, write_new_json

MODEL = os.environ.get("EXP25_MODEL", "claude-opus-5-5")
EFFORT = os.environ.get("EXP25_EFFORT", "high")
PERMISSION_MODE = os.environ.get("EXP25_PERMISSION_MODE", "bypassPermissions")
SCRUB_ENV = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT",
             "CLAUDE_CODE_SSE_PORT", "CLAUDE_PROJECT_DIR", "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX",
             "CODEX_THREAD_ID", "CODEX_TURN_ID", "AUTOWORK_TASK_ID", "AUTOWORK_RUN_ID", "TUAN_TASK_ID", "OLDPWD", "PWD")


def claude_binary() -> Path:
    found = os.environ.get("EXP25_CLAUDE") or shutil.which("claude")
    if not found:
        raise FileNotFoundError("claude is not on PATH")
    path = Path(found)
    if path.suffix.lower() in (".cmd", ".bat", ".ps1", ""):
        # npm installs a shell shim; launch and hash the build it starts instead.
        real = path.parent / "node_modules/@anthropic-ai/claude-code/bin/claude.exe"
        if real.is_file():
            return real
    return path


def claude_identity(binary: Path | None = None) -> dict:
    binary = binary or claude_binary()
    version = subprocess.run([str(binary), "--version"], capture_output=True, text=True).stdout.strip()
    return {"path": str(binary), "version": version, "sha256": sha256_file(binary)}


def projects_root() -> Path:
    return Path(os.environ.get("TUAN_CLAUDE_PROJECTS") or Path.home() / ".claude" / "projects")


def transcript_files(session_id: str, root: Path | None = None) -> dict:
    """The parent transcript and every subagent transcript stored beside it."""
    root = root or projects_root()
    parents = sorted(root.glob(f"*/{session_id}.jsonl"))
    children = sorted(p for parent in parents for p in parent.with_suffix("").glob("subagents/agent-*.jsonl"))
    return {"parent": parents, "children": children}


def argv(lane: dict, session_id: str, resume: bool, *, model=MODEL, effort=EFFORT, mode=PERMISSION_MODE) -> list:
    h = Path(lane["paths"]["harness"])
    args = [str(claude_binary()), "-p", "--output-format", "stream-json", "--verbose",
            "--model", model, "--effort", effort, "--permission-mode", mode,
            "--setting-sources", "project,local", "--settings", str(h / "settings.json"),
            "--strict-mcp-config", "--mcp-config", str(h / "mcp.json"), "--agents", str(h / "agents.json")]
    args += ["--resume", session_id] if resume else ["--session-id", session_id]
    return args


def environment(lane: dict, base: dict | None = None) -> dict:
    env = dict(base if base is not None else os.environ)
    for key in SCRUB_ENV:
        env.pop(key, None)
    tmp = Path(lane["paths"]["tmp"])
    tmp.mkdir(parents=True, exist_ok=True)
    env.update(TUAN_STORE=lane["meter"], TMP=str(tmp), TEMP=str(tmp), PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    return env


def pid_alive(pid: int) -> bool:
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout
        return str(pid) in out
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def summarize_events(path: Path) -> dict:
    events = read_jsonl(path) if path.is_file() else []
    init = next((e for e in events if e.get("type") == "system" and e.get("subtype") == "init"), None)
    result = next((e for e in reversed(events) if e.get("type") == "result"), None)
    keep = ("session_id", "model", "tools", "mcp_servers", "permissionMode", "agents", "apiKeySource", "cwd",
            "claude_code_version", "skills", "plugins", "slash_commands", "output_style")
    return {
        "init": {k: init.get(k) for k in keep if k in init} if init else None,
        "result": {k: result.get(k) for k in ("subtype", "is_error", "num_turns", "duration_ms", "session_id",
                                               "total_cost_usd", "usage", "modelUsage", "result") if k in result} if result else None,
        "events": len(events),
    }


class LaneBusy(RuntimeError):
    pass


def run_stage(lane: dict, record_root: Path, stage: str, prompt: str, *, session_id=None, resume=False,
              model=MODEL, effort=EFFORT, mode=PERMISSION_MODE, timeout=None, popen=subprocess.Popen) -> dict:
    """Run one lead turn. A lane runs one session at a time; a live lock refuses a second."""
    record_root = Path(record_root)
    lock = record_root / "running.json"
    if lock.exists():
        held = load_json(lock)
        if pid_alive(held["pid"]):
            raise LaneBusy(f"{lane['lane']} is already running pid {held['pid']}")
        write_new_json(record_root / f"interrupted-{held['sequence']:02d}.json", dict(held, found_stale_at=utcnow()))
        lock.unlink()
    sequence = 1 + max([int(p.name[:2]) for p in record_root.glob("[0-9][0-9]-*") if p.is_dir()], default=0)
    folder = record_root / f"{sequence:02d}-{stage}"
    folder.mkdir(parents=True)
    session_id = session_id or str(uuid.uuid4())
    args = argv(lane, session_id, resume, model=model, effort=effort, mode=mode)
    (folder / "prompt.txt").write_bytes(prompt.encode("utf-8"))
    identity = claude_identity(Path(args[0]))
    start = {"lane": lane["lane"], "stage": stage, "sequence": sequence, "session_id": session_id, "resume": resume,
             "argv": args, "model": model, "effort": effort, "permission_mode": mode, "claude": identity,
             "cwd": lane["paths"]["repo"], "prompt_sha256": sha256_bytes(prompt.encode("utf-8")), "started_at": utcnow()}
    clock = time.monotonic()
    with (folder / "events.jsonl").open("xb") as out, (folder / "stderr.log").open("xb") as err:
        proc = popen(args, cwd=lane["paths"]["repo"], stdin=subprocess.PIPE, stdout=out, stderr=err,
                     env=environment(lane))
        start["pid"] = proc.pid
        write_new_json(folder / "start.json", start)
        write_json(lock, {"pid": proc.pid, "sequence": sequence, "stage": stage, "session_id": session_id,
                          "started_at": start["started_at"]})
        try:
            proc.communicate(prompt.encode("utf-8"), timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()
    summary = summarize_events(folder / "events.jsonl")
    native_id = (summary["result"] or {}).get("session_id") or (summary["init"] or {}).get("session_id") or session_id
    end = {"exit": proc.returncode, "ended_at": utcnow(), "elapsed_seconds": round(time.monotonic() - clock, 3),
           "session_id": native_id, "same_session": native_id == session_id, **summary}
    write_new_json(folder / "end.json", end)
    lock.unlink(missing_ok=True)
    return {"folder": str(folder), "start": start, "end": end}


def sessions(record_root: Path) -> list:
    out = []
    for folder in sorted(p for p in Path(record_root).glob("[0-9][0-9]-*") if p.is_dir()):
        start = load_json(folder / "start.json") if (folder / "start.json").is_file() else None
        end = load_json(folder / "end.json") if (folder / "end.json").is_file() else None
        out.append({"folder": str(folder), "start": start, "end": end})
    return out


def current_session(record_root: Path) -> str | None:
    done = [s for s in sessions(record_root) if s["end"]]
    return done[-1]["end"]["session_id"] if done else None


def describe(record_root: Path) -> str:
    rows = []
    for s in sessions(record_root):
        e = s["end"] or {}
        rows.append(f"{Path(s['folder']).name}: exit={e.get('exit')} session={e.get('session_id')} turns={(e.get('result') or {}).get('num_turns')}")
    return "\n".join(rows) or "no sessions"


def dump(value) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False)
