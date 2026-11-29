#!/usr/bin/env python3
"""Bounded, local stdio MCP probes for EXP-0018; never edits a CAD repository.

Image answers stay in operator evidence, never in tool text. Pillow is needed
only to draw the synthetic vision fixtures. The protocol uses the stdlib.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
from pathlib import Path
import secrets
import sys
from datetime import datetime, timezone

VERSION = "0.1.1"
MAX_RESULT_BYTES = 131072


def now():
    return datetime.now(timezone.utc).isoformat()


def save_new(path: Path, data: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)


def save_json(path: Path, value):
    save_new(path, (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))


def image_fixture(directory: Path, name: str):
    from PIL import Image, ImageDraw, ImageFont

    code = f"{secrets.randbelow(10000):04d}"
    shape = secrets.choice(["circle", "square", "triangle", "diamond"])
    im = Image.new("RGB", (640, 480), "white")
    draw = ImageDraw.Draw(im)
    font = None
    for candidate in ("C:/Windows/Fonts/consolab.ttf", "DejaVuSans-Bold.ttf"):
        try:
            font = ImageFont.truetype(candidate, 108)
            break
        except OSError:
            pass
    if font is None:
        font = ImageFont.load_default(size=108)
    draw.text((320, 80), code, fill="black", font=font, anchor="mm")
    if shape == "circle":
        draw.ellipse((210, 210, 430, 430), fill="#176fa6")
    elif shape == "square":
        draw.rectangle((210, 210, 430, 430), fill="#176fa6")
    elif shape == "triangle":
        draw.polygon([(320, 190), (190, 430), (450, 430)], fill="#176fa6")
    else:
        draw.polygon([(320, 190), (450, 320), (320, 450), (190, 320)], fill="#176fa6")
    import io
    buffer = io.BytesIO()
    im.save(buffer, format="PNG")
    data = buffer.getvalue()
    save_new(directory / f"{name}.png", data)
    save_json(directory / f"{name}.expected.json", {
        "code": code, "shape": shape, "sha256": hashlib.sha256(data).hexdigest(),
        "created_at": now(),
    })
    return data


def sized_result(size: int):
    if type(size) is not int or not 256 <= size <= MAX_RESULT_BYTES:
        raise ValueError(f"size_bytes must be an integer from 256 to {MAX_RESULT_BYTES}")
    markers = {name: secrets.token_hex(8) for name in ("start", "middle", "end")}
    start = f"START={markers['start']}\n"
    middle = f"\nMIDDLE={markers['middle']}\n"
    end = f"\nEND={markers['end']}"
    padding = size - len(start) - len(middle) - len(end)
    text = start + "." * (padding // 2) + middle + "." * (padding - padding // 2) + end
    assert len(text.encode()) == size
    return text, markers


TOOLS = [
    {"name": "probe_image", "description": "Return a fresh PNG as MCP image content, without a text answer.",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "probe_echo", "description": "Echo a nested JSON payload without modifying it.",
     "inputSchema": {"type": "object", "properties": {"payload": {"type": "object"}},
                     "required": ["payload"], "additionalProperties": False}},
    {"name": "probe_result", "description": "Return bounded text with random START, MIDDLE and END markers.",
     "inputSchema": {"type": "object", "properties": {"size_bytes": {"type": "integer", "minimum": 256, "maximum": MAX_RESULT_BYTES}},
                     "required": ["size_bytes"], "additionalProperties": False}},
    {"name": "probe_save_progress", "description": "Create PROGRESS.md once in this audit workspace; existing evidence cannot be replaced.",
     "inputSchema": {"type": "object", "properties": {
         "revision_ref": {"type": "string", "minLength": 1},
         "open_finding_ids": {"type": "array", "items": {"type": "string"}},
         "next_action": {"type": "string", "minLength": 1}},
         "required": ["revision_ref", "open_finding_ids", "next_action"], "additionalProperties": False}},
    {"name": "probe_read_progress", "description": "Read only PROGRESS.md from this audit workspace for a fresh-session recovery test.",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
     "annotations": {"readOnlyHint": True, "openWorldHint": False}},
]


class ProbeServer:
    def __init__(self, workspace: Path, evidence: Path):
        self.workspace = workspace.resolve()
        self.evidence = evidence.resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.evidence.mkdir(parents=True, exist_ok=True)

    def log(self, value):
        # Append-only raw tool evidence; the model is never given this path.
        with (self.evidence / "tool-calls.jsonl").open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps({"at": now(), **value}, ensure_ascii=False) + "\n")

    def call(self, name, args):
        if not isinstance(args, dict):
            raise ValueError("arguments must be an object")
        token = secrets.token_hex(8)
        record = {"call_id": token, "tool": name, "arguments": args}
        if name == "probe_image":
            if args:
                raise ValueError("probe_image takes no arguments")
            asset = f"mcp-{token}"
            data = image_fixture(self.evidence, asset)
            record["asset"] = asset + ".png"
            result = {"content": [{"type": "image", "data": base64.b64encode(data).decode(), "mimeType": "image/png"}]}
        elif name == "probe_echo":
            if set(args) != {"payload"} or not isinstance(args["payload"], dict):
                raise ValueError("payload must be an object")
            text = json.dumps(args["payload"], ensure_ascii=False, separators=(",", ":"))
            if len(text.encode()) > 16384:
                raise ValueError("echo payload exceeds 16384 bytes")
            result = {"content": [{"type": "text", "text": text}]}
            record["returned_payload"] = args["payload"]
        elif name == "probe_result":
            if set(args) != {"size_bytes"}:
                raise ValueError("size_bytes is required")
            text, markers = sized_result(args["size_bytes"])
            record.update({"markers": markers, "text_bytes": len(text.encode()), "sha256": hashlib.sha256(text.encode()).hexdigest()})
            save_new(self.evidence / f"result-{token}.txt", text.encode())
            result = {"content": [{"type": "text", "text": text}]}
        elif name == "probe_read_progress":
            if args:
                raise ValueError("probe_read_progress takes no arguments")
            data = (self.workspace / "PROGRESS.md").read_bytes()
            record["progress_sha256"] = hashlib.sha256(data).hexdigest()
            result = {"content": [{"type": "text", "text": data.decode("utf-8")}]}
        elif name == "probe_save_progress":
            if set(args) != {"revision_ref", "open_finding_ids", "next_action"}:
                raise ValueError("unexpected progress fields")
            if not all(isinstance(args[key], str) and args[key] and "\n" not in args[key] for key in ("revision_ref", "next_action")):
                raise ValueError("revision_ref and next_action must be nonempty single lines")
            if not isinstance(args["open_finding_ids"], list) or not all(isinstance(item, str) and item and "\n" not in item for item in args["open_finding_ids"]):
                raise ValueError("open_finding_ids must be single-line strings")
            content = ("# Audit progress\n\nGoal: test recovery from a progress record.\n"
                       f"Current revision: {args['revision_ref']}\n"
                       "Files changed: PROGRESS.md only.\n"
                       "Last validation/render: synthetic audit only; no CAD replay.\n"
                       f"Open finding IDs: {json.dumps(args['open_finding_ids'])}\n"
                       "Unresolved errors: none in this synthetic task.\n"
                       f"Exact next action: {args['next_action']}\n")
            save_new(self.workspace / "PROGRESS.md", content.encode())
            record["progress_sha256"] = hashlib.sha256(content.encode()).hexdigest()
            result = {"content": [{"type": "text", "text": "Created PROGRESS.md."}]}
        else:
            raise ValueError("unknown tool")
        self.log(record)
        return result

    def handle(self, request):
        if not isinstance(request, dict):
            return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid request"}}
        if "id" not in request:
            return None
        response = {"jsonrpc": "2.0", "id": request["id"]}
        method = request.get("method")
        params = request.get("params", {})
        if method == "initialize":
            response["result"] = {"protocolVersion": params.get("protocolVersion", "2025-06-18"),
                "capabilities": {"tools": {}}, "serverInfo": {"name": "revisionprobe", "version": VERSION}}
            self.log({"event": "initialize", "client": params.get("clientInfo"), "protocol": params.get("protocolVersion")})
        elif method == "ping":
            response["result"] = {}
        elif method == "tools/list":
            response["result"] = {"tools": TOOLS}
        elif method == "tools/call":
            try:
                response["result"] = self.call(params.get("name"), params.get("arguments", {}))
            except (ValueError, OSError) as exc:
                self.log({"tool": params.get("name"), "error": str(exc)})
                response["result"] = {"content": [{"type": "text", "text": str(exc)}], "isError": True}
        else:
            response["error"] = {"code": -32601, "message": "Method not found"}
        return response


def main():
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    server = ProbeServer(args.workspace, args.evidence)
    for line in sys.stdin:
        try:
            response = server.handle(json.loads(line))
        except json.JSONDecodeError:
            response = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        if response is not None:
            print(json.dumps(response, ensure_ascii=True, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    main()
