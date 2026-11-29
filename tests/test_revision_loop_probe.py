"""Test evidence integrity and protocol boundaries without invoking an agent."""
import base64
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from revision_loop_probe import ProbeServer, sized_result


class RevisionProbeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.server = ProbeServer(self.root / "workspace", self.root / "evidence")

    def test_nested_arguments_roundtrip_preserves_unicode_null_and_types(self):
        payload = {"camera": {"shot": {"coordinates": [1.25, -2, None], "enabled": True}}, "note": "Ω \\ literal"}
        result = self.server.call("probe_echo", {"payload": payload})
        self.assertEqual(json.loads(result["content"][0]["text"]), payload)
        evidence = json.loads((self.root / "evidence/tool-calls.jsonl").read_text())
        self.assertEqual(evidence["returned_payload"], payload)

    def test_result_has_exact_byte_size_and_non_predictable_markers(self):
        text, markers = sized_result(8192)
        other, other_markers = sized_result(8192)
        self.assertEqual(len(text.encode()), 8192)
        self.assertNotEqual(markers, other_markers)
        for key, value in markers.items():
            self.assertIn(key.upper() + "=" + value, text)

    def test_result_size_is_bounded_and_does_not_coerce_types(self):
        for size in (0, 255, 131073, True, "1024", 1024.0):
            with self.subTest(size=size), self.assertRaises(ValueError):
                sized_result(size)

    def test_progress_refuses_overwrite_and_arbitrary_paths(self):
        value = {"revision_ref": "sha256:abc", "open_finding_ids": ["F1"], "next_action": "Capture."}
        self.server.call("probe_save_progress", value)
        before = (self.root / "workspace/PROGRESS.md").read_bytes()
        with self.assertRaises(FileExistsError):
            self.server.call("probe_save_progress", {**value, "revision_ref": "replacement"})
        with self.assertRaises(ValueError):
            self.server.call("probe_save_progress", {**value, "path": "../other.md"})
        self.assertEqual((self.root / "workspace/PROGRESS.md").read_bytes(), before)

    def test_image_answer_is_not_exposed_in_text_or_png_metadata(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow is required for the optional image probe")
        response = self.server.call("probe_image", {})
        self.assertEqual(len(response["content"]), 1)
        block = response["content"][0]
        self.assertEqual(block["type"], "image")
        self.assertNotIn("text", block)
        image = Image.open(io.BytesIO(base64.b64decode(block["data"])))
        self.assertEqual(image.size, (640, 480))
        self.assertEqual(image.info, {})
        self.assertEqual(list((self.root / "workspace").iterdir()), [])
        self.assertEqual(len(list((self.root / "evidence").glob("*.expected.json"))), 1)

    def test_progress_reader_is_confined_to_the_durable_record(self):
        self.server.call("probe_save_progress", {"revision_ref": "sha256:test", "open_finding_ids": ["F2"], "next_action": "Capture."})
        response = self.server.call("probe_read_progress", {})
        self.assertEqual(response["content"][0]["text"], (self.root / "workspace/PROGRESS.md").read_text())
        with self.assertRaises(ValueError):
            self.server.call("probe_read_progress", {"path": "../secret"})

    def test_notifications_have_no_response_and_unknown_methods_fail(self):
        self.assertIsNone(self.server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}))
        response = self.server.handle({"jsonrpc": "2.0", "id": 7, "method": "arbitrary-method"})
        self.assertEqual(response["id"], 7)
        self.assertEqual(response["error"]["code"], -32601)


if __name__ == "__main__":
    unittest.main()
