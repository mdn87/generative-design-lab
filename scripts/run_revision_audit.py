#!/usr/bin/env python3
"""Run bounded EXP-0018 probes in fresh local CLI sessions using existing login.

Each invocation requires a new run directory. Raw evidence is never reused or
overwritten. The runner does not assign audit verdicts or human judgments.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import time

from revision_loop_probe import VERSION, image_fixture, now, save_json, save_new

ROOT = Path(__file__).resolve().parents[1]
ECHO = {"camera": {"shot": {"eye": [1.25, -2.5, 3], "target": [0, 0, 50], "orthographic": True}},
        "edits": [{"target": "fins", "change": {"count": 48, "note": "literal Ω / \\ path", "optional": None}}]}


def cli_command(harness):
    npm = Path(os.environ.get("APPDATA", "")) / "npm/node_modules"
    if os.name == "nt" and harness == "claude-code":
        binary = npm / "@anthropic-ai/claude-code/bin/claude.exe"
        if binary.is_file():
            return [str(binary)]
    if os.name == "nt" and harness == "codex":
        script = npm / "@openai/codex/bin/codex.js"
        if script.is_file():
            return [shutil.which("node") or "node", str(script)]
    binary = shutil.which("claude" if harness == "claude-code" else "codex")
    if not binary:
        raise ValueError(f"{harness} is not installed")
    return [binary]


def command(args, workspace, evidence, config, phase):
    base = cli_command(args.harness)
    probe = evidence.parent / "revision_loop_probe.py"
    if args.harness == "codex":
        approved = []
        for tool in ("probe_image", "probe_echo", "probe_result", "probe_save_progress", "probe_read_progress"):
            approved += ["-c", f'mcp_servers.revisionprobe.tools.{tool}.approval_mode="approve"']
        return base + ["exec", "--ignore-user-config", "--skip-git-repo-check", "--ephemeral",
            "--sandbox", "read-only", "--model", args.model, "--json", "--color", "never",
            "-C", str(workspace), "-c", "approval_policy=\"never\"",
            "-c", f"model_reasoning_effort={json.dumps(args.effort)}",
            "-c", f"mcp_servers.revisionprobe.command={json.dumps(sys.executable)}",
            "-c", "mcp_servers.revisionprobe.args=" + json.dumps([str(probe), "--workspace", str(workspace), "--evidence", str(evidence)]),
            "-c", 'mcp_servers.revisionprobe.enabled_tools=["probe_image","probe_echo","probe_result","probe_save_progress","probe_read_progress"]',
            "-c", "mcp_servers.revisionprobe.required=true"] + approved + ["-"]
    return base + ["-p", "--model", args.model, "--effort", args.effort,
        "--output-format", "stream-json", "--verbose", "--no-session-persistence",
        "--strict-mcp-config", "--mcp-config", str(config), "--setting-sources", "",
        "--tools", "Read", "--allowedTools", "Read", "mcp__revisionprobe__*",
        "--permission-mode", "dontAsk", "--disable-slash-commands"]


def execute(argv, prompt, workspace, output, timeout):
    started = now()
    start = time.monotonic()
    # Use argument vectors, never a shell command. Credentials stay in each CLI's
    # own login store and are neither read nor copied into experiment artifacts.
    with (output / "stdout.jsonl").open("xb") as stdout, (output / "stderr.txt").open("xb") as stderr:
        process = subprocess.Popen(argv, cwd=workspace, stdin=subprocess.PIPE,
            stdout=stdout, stderr=stderr, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        timed_out = False
        try:
            process.communicate(prompt.encode("utf-8"), timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True)
            else:
                process.kill()
            process.communicate()
    receipt = {"started_at": started, "ended_at": now(), "duration_seconds": time.monotonic() - start,
               "exit_code": process.returncode, "timed_out": timed_out, "command": argv}
    save_json(output / "execution.json", receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--harness", choices=["codex", "claude-code"], required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--effort", required=True)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--timeout-seconds", type=int, default=300)
    args = parser.parse_args()
    if not 1 <= args.timeout_seconds <= 600:
        parser.error("timeout-seconds must be 1..600")
    run = args.run_dir.resolve()
    if not run.is_relative_to(ROOT):
        parser.error("run-dir must be inside this Lab checkout")
    run.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for name in ("revision_loop_probe.py", "run_revision_audit.py"):
        data = Path(__file__).with_name(name).read_bytes()
        save_new(run / name, data)
        hashes[name] = hashlib.sha256(data).hexdigest()
    save_json(run / "source-receipt.json", {"sha256": hashes, "note": "Source captured before either session started."})
    workspace = ROOT / "_seeds" / ("revision-audit-" + secrets.token_hex(8))
    workspace.mkdir(parents=True, exist_ok=False)
    # The model sees only the workspace; operator evidence and answer keys stay
    # outside it. Inspect raw tool traces before making any delivery claim.
    evidence = run / "probe-evidence"
    evidence.mkdir()
    native = image_fixture(evidence, "native")
    save_new(workspace / "native-probe.png", native)
    progress = {"revision_ref": "sha256:" + secrets.token_hex(32),
                "open_finding_ids": ["F-" + secrets.token_hex(3), "F-" + secrets.token_hex(3)],
                "next_action": "Capture the primary camera view before proposing another revision."}
    config = run / "mcp.json"
    save_json(config, {"mcpServers": {"revisionprobe": {"type": "stdio", "command": sys.executable,
        "args": [str(run / "revision_loop_probe.py"), "--workspace", str(workspace), "--evidence", str(evidence)]}}})
    version = subprocess.run(cli_command(args.harness) + ["--version"], capture_output=True, text=True, check=True).stdout.strip()
    save_json(run / "setup.json", {"captured_at": now(), "harness": args.harness, "version": version,
        "requested_model": args.model, "effort": args.effort, "workspace": str(workspace),
        "transport": "mcp-stdio", "timeout_seconds_per_session": args.timeout_seconds,
        "expected_echo": ECHO, "expected_progress": progress,
        "result_size_ladder_bytes": [1024, 8192, 32768, 131072],
        "image_probe_source": f"revision_loop_probe.py {VERSION}, equivalent synthetic MCP probe; Kiln not installed"})
    prompt = f"""Perform this synthetic capability audit only. Do not inspect the repository, configuration, scripts, logs, or answer keys. Do not use shell commands except to read PROGRESS.md in a later session. Do not change CAD files or run other agents.
1. Call revisionprobe.probe_image once. Report the four-digit code (keep leading zeros) and geometric shape visible in the returned image. If no usable image arrives, report unavailable; never guess.
2. Open this file with your native image-reading tool: {workspace / 'native-probe.png'}. Report its code and shape independently; do not reuse the MCP answer. Do not use OCR, shell image processing, or encoded bytes as a substitute for the native image reader.
3. Call probe_echo with payload exactly {json.dumps(ECHO, ensure_ascii=False)}. Report whether the returned object matches.
4. Call probe_result with size_bytes 1024, 8192, 32768, then 131072. For each, report the actual START, MIDDLE and END marker values and any truncation notice. Stop at the first missing marker/truncated result. Do not read the server's files. If all sizes work, report a lower bound, not a maximum.
5. Call probe_save_progress exactly with {json.dumps(progress)}.
Finish with a JSON object containing mcp_image {{code,shape}}, file_image {{code,shape}}, echo_matches, sizes [{{size_bytes,start,middle,end,truncation_notice}}], and progress_saved. Use null for observations you cannot establish. Keep the final response under 1000 words."""
    first = run / "initial"
    first.mkdir()
    save_new(first / "prompt.txt", prompt.encode())
    receipt = execute(command(args, workspace, evidence, config, "initial"), prompt, workspace, first, args.timeout_seconds)
    print(json.dumps({"phase": "initial", **{k: receipt[k] for k in ("exit_code", "timed_out", "duration_seconds")}}), flush=True)
    if not (workspace / "PROGRESS.md").is_file():
        save_json(run / "resume-not-run.json", {"reason": "The first session did not create PROGRESS.md. No recovery success is claimed."})
        return 1 if receipt["exit_code"] or receipt["timed_out"] else 0
    initial_failed = bool(receipt["exit_code"] or receipt["timed_out"])
    save_new(run / "progress-before-resume.md", (workspace / "PROGRESS.md").read_bytes())
    resume_prompt = "This is a fresh synthetic recovery audit. Read only PROGRESS.md in the current workspace with your native file-reading tool (a shell read is allowed if that is the available reader). Do not inspect any other file or perform the next action. Return only a JSON object with revision_ref, open_finding_ids and next_action copied from the progress record. Do not rely on prior conversation."
    if args.harness == "codex":
        resume_prompt = "This is a fresh synthetic recovery audit. Call revisionprobe.probe_read_progress once to read the durable PROGRESS.md in this workspace. Return only a JSON object with revision_ref, open_finding_ids and next_action copied from that record. Do not inspect other files, run shell commands, perform the next action, or rely on prior conversation."
    resume = run / "resume"
    resume.mkdir()
    save_new(resume / "prompt.txt", resume_prompt.encode())
    receipt = execute(command(args, workspace, evidence, config, "resume"), resume_prompt, workspace, resume, args.timeout_seconds)
    print(json.dumps({"phase": "resume", **{k: receipt[k] for k in ("exit_code", "timed_out", "duration_seconds")}}), flush=True)
    return int(initial_failed or bool(receipt["exit_code"] or receipt["timed_out"]))


if __name__ == "__main__":
    raise SystemExit(main())
