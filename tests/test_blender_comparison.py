"""Tests for the offline blinded Blender comparison report (synthetic inputs only)."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image, PngImagePlugin

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import blender_comparison as bc  # noqa: E402

SIZE = 24
IMG_RE = re.compile(r'<img id="img-([AB])-(\w+)" src="data:image/png;base64,([^"]+)"')


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def png_bytes(color: tuple[int, int, int, int], size: tuple[int, int] = (SIZE, SIZE), text: str | None = None) -> bytes:
    info = None
    if text is not None:
        info = PngImagePlugin.PngInfo()
        info.add_text("Comment", text)
    buffer = io.BytesIO()
    Image.new("RGBA", size, color).save(buffer, format="PNG", pnginfo=info)
    return buffer.getvalue()


def make_input(parent: Path, name: str, color: tuple[int, int, int], layer: list | None = None, text: str | None = None) -> Path:
    root = parent / name
    (root / "views").mkdir(parents=True)
    (root / "qa").mkdir()
    artifacts = {}
    for index, view in enumerate(bc.VIEWS):
        data = png_bytes((color[0], color[1], color[2] + index, 255), text=text)
        (root / "views" / f"{view}.png").write_bytes(data)
        artifacts[f"views/{view}.png"] = sha(data)
    layer_data = json.dumps(layer if layer is not None else [[0, 0, 10, 0, "perimeter"], [10, 0, 10, 5, "infill"]]).encode()
    (root / "qa" / "layer.json").write_bytes(layer_data)
    artifacts["qa/layer.json"] = sha(layer_data)
    manifest = {
        "schema_version": 1,
        "status": "passed",
        "source_sha256": "a" * 64,
        "profile_sha256": "b" * 64,
        "parameters": {
            "size_mm": 40.0,
            "triangles": 5000,
            "layer_mm": 0.2,
            "yaw": 15.0,
            "render_size": SIZE,
            "tolerances": {"volume_pct": 1.0},
        },
        "artifacts": artifacts,
    }
    (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return root


def edit_manifest(root: Path, change) -> None:
    path = root / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    change(manifest)
    path.write_text(json.dumps(manifest), encoding="utf-8")


def replace_artifact(root: Path, rel: str, data: bytes) -> None:
    (root / rel).write_bytes(data)
    edit_manifest(root, lambda m: m["artifacts"].__setitem__(rel, sha(data)))


class BlenderComparisonTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.first = make_input(self.tmp, "method-blender-job-0001", (200, 10, 10), [[0, 0, 10, 0, "perimeter"]])
        self.second = make_input(self.tmp, "method-legacy-job-0002", (10, 10, 200), [[0, 0, 20, 10, "infill"]])
        self.counter = 0

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def out(self) -> Path:
        self.counter += 1
        return self.tmp / "reports" / f"out-{self.counter}"

    def run_ok(self, first_is_a: bool = True) -> tuple[Path, str, dict]:
        with mock.patch.object(bc, "_choose_first_is_a", return_value=first_is_a):
            index = bc.write_comparison(self.first, self.second, self.out())
        html_text = index.read_text(encoding="utf-8")
        record = json.loads((index.parent / "comparison.json").read_text(encoding="utf-8"))
        return index, html_text, record

    def assert_fails(self, pattern: str) -> Path:
        out = self.out()
        with self.assertRaisesRegex(bc.ComparisonError, pattern):
            bc.write_comparison(self.first, self.second, out)
        failure = json.loads((out / "failure.json").read_text(encoding="utf-8"))
        self.assertEqual(failure["status"], "failed")
        self.assertFalse((out / "index.html").exists())
        self.assertFalse((out / "comparison.json").exists())
        return out

    def test_writes_blinded_self_contained_report(self) -> None:
        for first_is_a in (True, False):
            with self.subTest(first_is_a=first_is_a):
                index, html_text, record = self.run_ok(first_is_a)
                self.assertEqual(index.name, "index.html")
                self.assertEqual(sorted(p.name for p in index.parent.iterdir()), ["comparison.json", "index.html"])
                expected = {"A": "first", "B": "second"} if first_is_a else {"A": "second", "B": "first"}
                self.assertEqual(record["allocation"]["sides"], expected)
                self.assertEqual(record["html"]["sha256"], sha(index.read_bytes()))
                manifests = {"first": self.first, "second": self.second}
                for role, root in manifests.items():
                    self.assertEqual(record["inputs"][role]["manifest_sha256"], sha((root / "manifest.json").read_bytes()))

                # Anonymous, offline, no allocation or prompt in the HTML.
                for leak in ("method-", "job-", str(self.tmp), "first", "second", "http:", "https:", "<script", "<form", "prompt", "<iframe", "<link"):
                    self.assertNotIn(leak, html_text)
                self.assertIn("Content-Security-Policy", html_text)

                # Fixed selector order and equal-size embedded A/B images bound in comparison.json.
                labels = re.findall(r'<label for="view-(\w+)">', html_text)
                self.assertEqual(labels, list(bc.VIEWS))
                images = IMG_RE.findall(html_text)
                self.assertEqual(len(images), 8)
                bindings = {m["element_id"]: m for m in record["media"]}
                for side, view, encoded in images:
                    data = base64.b64decode(encoded)
                    binding = bindings[f"img-{side}-{view}"]
                    self.assertEqual(binding["embedded_png_sha256"], sha(data))
                    source = manifests[expected[side]] / "views" / f"{view}.png"
                    self.assertEqual(binding["source_sha256"], sha(source.read_bytes()))
                    with Image.open(io.BytesIO(data)) as got, Image.open(source) as want:
                        self.assertEqual(got.size, (SIZE, SIZE))
                        self.assertEqual(got.convert("RGBA").tobytes(), want.convert("RGBA").tobytes())
                    self.assertIn(f'id="img-{side}-{view}" src="data:image/png;base64,{encoded}" width="{SIZE}" height="{SIZE}"', html_text)

    def test_slices_share_one_scale(self) -> None:
        _, html_text, record = self.run_ok(True)
        self.assertAlmostEqual(record["plot"]["scale_px_per_unit"], 22.4)
        self.assertEqual(record["plot"]["features"], ["infill", "perimeter"])
        svg_a = re.search(r'<svg id="slice-A".*?</svg>', html_text, re.S).group(0)
        svg_b = re.search(r'<svg id="slice-B".*?</svg>', html_text, re.S).group(0)
        self.assertIn('viewBox="0 0 480 480"', svg_a)
        self.assertIn('viewBox="0 0 480 480"', svg_b)
        self.assertIn('class="feature-1" d="M16.00 352.00L240.00 352.00"', svg_a)
        self.assertIn('class="feature-0" d="M16.00 352.00L464.00 128.00"', svg_b)

    def test_png_metadata_is_not_embedded(self) -> None:
        self.first = make_input(self.tmp, "meta-a", (200, 10, 10), text="job=/secret/job-path")
        self.second = make_input(self.tmp, "meta-b", (10, 10, 200), text="job=/secret/job-path")
        _, html_text, _ = self.run_ok(True)
        for _, _, encoded in IMG_RE.findall(html_text):
            self.assertNotIn(b"secret", base64.b64decode(encoded))

    def test_default_allocation_uses_random_source(self) -> None:
        for value, expected in ((0, "first"), (1, "second")):
            with mock.patch.object(bc.secrets, "randbelow", return_value=value) as randbelow:
                index = bc.write_comparison(self.first, self.second, self.out())
            randbelow.assert_called_once_with(2)
            record = json.loads((index.parent / "comparison.json").read_text(encoding="utf-8"))
            self.assertEqual(record["allocation"]["sides"]["A"], expected)

    def test_existing_output_is_protected(self) -> None:
        out = self.out()
        out.mkdir(parents=True)
        (out / "keep.txt").write_text("keep", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            bc.write_comparison(self.first, self.second, out)
        self.assertEqual([p.name for p in out.iterdir()], ["keep.txt"])
        self.assertEqual((out / "keep.txt").read_text(encoding="utf-8"), "keep")

    def test_output_inside_input_is_rejected(self) -> None:
        out = self.first / "report"
        with self.assertRaisesRegex(bc.ComparisonError, "overlap"):
            bc.write_comparison(self.first, self.second, out)
        self.assertFalse(out.exists())

    def test_hash_mismatch_preserves_failure_evidence(self) -> None:
        (self.second / "views" / "front.png").write_bytes(png_bytes((1, 2, 3, 255)))
        self.assert_fails("SHA-256 mismatch")

    def test_requires_equal_source_profile_and_parameters(self) -> None:
        cases = {
            "source_sha256": lambda m: m.__setitem__("source_sha256", "c" * 64),
            "profile_sha256": lambda m: m.__setitem__("profile_sha256", "c" * 64),
            "parameters": lambda m: m["parameters"]["tolerances"].__setitem__("volume_pct", 2.0),
        }
        for pattern, change in cases.items():
            with self.subTest(pattern=pattern):
                self.second = make_input(self.tmp, f"diff-{pattern}", (10, 10, 200))
                edit_manifest(self.second, change)
                self.assert_fails(pattern)
        self.second = make_input(self.tmp, "diff-int-float", (10, 10, 200))
        edit_manifest(self.second, lambda m: m["parameters"].__setitem__("yaw", 15))
        self.assert_fails("parameters differ")

    def test_rejects_invalid_manifests(self) -> None:
        cases = [
            ("schema_version", lambda m: m.__setitem__("schema_version", True)),
            ("schema_version", lambda m: m.__setitem__("schema_version", "1")),
            ("status", lambda m: m.__setitem__("status", "failed")),
            ("source_sha256", lambda m: m.__setitem__("source_sha256", "A" * 64)),
            ("render_size", lambda m: m["parameters"].__setitem__("render_size", 0)),
            ("missing yaw", lambda m: m["parameters"].pop("yaw")),
            ("artifacts missing", lambda m: m["artifacts"].pop("views/back.png")),
            ("relative POSIX", lambda m: m["artifacts"].__setitem__("views\\x.png", "d" * 64)),
            ("not normalized", lambda m: m["artifacts"].__setitem__("views/../../x.png", "d" * 64)),
            ("relative POSIX", lambda m: m["artifacts"].__setitem__("/etc/passwd", "d" * 64)),
        ]
        for index, (pattern, change) in enumerate(cases):
            with self.subTest(pattern=pattern, index=index):
                self.first = make_input(self.tmp, f"bad-{index}", (200, 10, 10))
                edit_manifest(self.first, change)
                self.assert_fails(pattern)

    def test_rejects_unreadable_or_wrong_size_png(self) -> None:
        replace_artifact(self.first, "views/side.png", b"\x89PNG\r\n\x1a\nnot really a png")
        self.assert_fails("unreadable PNG")
        self.first = make_input(self.tmp, "wrong-size", (200, 10, 10))
        replace_artifact(self.first, "views/side.png", png_bytes((1, 1, 1, 255), size=(SIZE, SIZE + 1)))
        self.assert_fails("expected")
        self.first = make_input(self.tmp, "not-png", (200, 10, 10))
        buffer = io.BytesIO()
        Image.new("RGB", (SIZE, SIZE)).save(buffer, format="JPEG")
        replace_artifact(self.first, "views/side.png", buffer.getvalue())
        self.assert_fails("not a PNG")

    def test_rejects_bad_layer_paths(self) -> None:
        cases = [
            (b'[[0, 0, 1e999, 0, "wall"]]', "non-finite"),
            (b'[[0, NaN, 1, 0, "wall"]]', "non-finite"),
            (b'[[0, 0, true, 0, "wall"]]', "non-finite"),
            (b'[[0, 0, 1, 0]]', "feature"),
            (b'[[0, 0, 1, 0, ""]]', "feature"),
            (b"[]", "non-empty"),
        ]
        for index, (data, pattern) in enumerate(cases):
            with self.subTest(data=data):
                self.second = make_input(self.tmp, f"layer-{index}", (10, 10, 200))
                replace_artifact(self.second, "qa/layer.json", data)
                self.assert_fails(pattern)

    def test_rejects_symlink_escape(self) -> None:
        outside = self.tmp / "outside.png"
        data = png_bytes((5, 5, 5, 255))
        outside.write_bytes(data)
        target = self.first / "views" / "front.png"
        target.unlink()
        try:
            os.symlink(outside, target)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"symlinks unavailable: {exc}")
        edit_manifest(self.first, lambda m: m["artifacts"].__setitem__("views/front.png", sha(data)))
        self.assert_fails("escapes")


if __name__ == "__main__":
    unittest.main()
