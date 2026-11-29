"""Freeze the common bundle and the private package once, and re-verify both later."""
from __future__ import annotations

import subprocess
from pathlib import Path

from . import bundle, runtime, teams
from .common import LAB_START, ROOT, TABLEFORGE_REV, load_json, sha256_bytes, sha256_file, utcnow, write_new_json


def tool_identity() -> dict:
    def version(*cmd):
        r = subprocess.run(list(cmd), capture_output=True, text=True)
        return (r.stdout or r.stderr).strip().splitlines()[0] if (r.stdout or r.stderr).strip() else None
    import importlib.metadata as md
    return {"claude": runtime.claude_identity(), "tuan": md.version("tuan"), "torc": version("torc", "--version"),
            "tuan_hook_sha256": sha256_file(teams.HOOK), "git": version("git", "--version")}


def paths(private: Path) -> dict:
    frozen = Path(private) / "frozen"
    return {"frozen": frozen, "bundle": frozen / "bundle", "private": frozen / "private", "record": frozen / "freeze.json"}


def freeze(private: Path) -> dict:
    p = paths(private)
    if p["record"].exists():
        raise FileExistsError(f"{p['record']} exists; the inputs are already frozen")
    if not subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", f"{LAB_START}^{{commit}}"]).returncode == 0:
        raise ValueError("The lab start commit is missing")
    manifest = bundle.build_bundle(p["bundle"])
    private_freeze = bundle.build_private(p["private"], p["bundle"])
    record = {"frozen_at": utcnow(), "lab_start": LAB_START, "tableforge_revision": TABLEFORGE_REV,
              "bundle_sha256": manifest["bundle_sha256"], "manifest_sha256": sha256_file(p["bundle"] / "manifest.json"),
              "private": private_freeze, "tools": tool_identity()}
    write_new_json(p["record"], record)
    return record


def verify(private: Path, *, sources=True) -> dict:
    p = paths(private)
    record = load_json(p["record"])
    result = {"bundle": bundle.verify_bundle(p["bundle"]), "private": bundle.verify_private(p["private"], record["private"])}
    if sources:
        try:
            fresh = bundle.source_files()
            frozen = load_json(p["bundle"] / "manifest.json")["files"]
            drift = sorted(rel for rel, item in fresh.items()
                           if frozen.get(f"tableforge/relay-v1/{rel}", {}).get("sha256") != sha256_bytes(item["data"]))
            result["sources"] = {"ok": not drift, "drift": drift}
        except Exception as exc:  # a missing checkout is a finding, not a crash
            result["sources"] = {"ok": False, "error": repr(exc)}
    tools = tool_identity()
    qualified = [r for r in sorted((Path(private) / "preflight").glob("*/report.json")) if load_json(r).get("ok")]
    latest_tools = load_json(qualified[-1]).get("tools") if qualified else None
    # A tool update is acceptable only once a passing preflight has run on exactly that build.
    result["tools"] = {"ok": tools == record["tools"] or tools == latest_tools, "frozen": record["tools"],
                       "latest_passing_preflight": latest_tools, "now": tools}
    result["ok"] = all(v["ok"] for v in result.values() if isinstance(v, dict))
    return result
