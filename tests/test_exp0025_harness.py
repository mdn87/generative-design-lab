"""Contracts of the EXP-0025 coordinator harness, exercised on synthetic inputs."""
import json
import sqlite3
import subprocess
import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request, urlopen

HARNESS = next((Path(__file__).resolve().parents[1] / "experiments").glob("EXP-0025-*/harness"))
sys.path.insert(0, str(HARNESS))

from exp25 import accounting, bundle, checkpoints, prompts, review, teams  # noqa: E402
from exp25.common import canonical, sha256_bytes  # noqa: E402

def synthetic_sources():
    return bundle.synthetic_sources()


class BundleTest(unittest.TestCase):
    def test_bundle_is_deterministic_and_any_changed_fixture_is_detected(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            first = bundle.build_bundle(root / "one", synthetic_sources())
            second = bundle.build_bundle(root / "two", synthetic_sources())
            self.assertEqual(first["bundle_sha256"], second["bundle_sha256"])
            self.assertEqual(first["files"]["tableforge/relay-v1/art/shrine-scene.png"]["pixels"], [256, 144])
            self.assertTrue(bundle.verify_bundle(root / "one", slicer=False)["ok"])
            art = root / "one/tableforge/relay-v1/art/shrine-scene.png"
            data = bytearray(art.read_bytes())
            data[-20] ^= 1
            art.write_bytes(bytes(data))
            (root / "one/tableforge/relay-v1/art/quarantine-thumb.png").unlink()
            (root / "one/board/notes.txt").write_text("added", encoding="utf-8")
            result = bundle.verify_bundle(root / "one", slicer=False)
            self.assertFalse(result["ok"])
            self.assertEqual(result["changed"], ["tableforge/relay-v1/art/shrine-scene.png"])
            self.assertEqual(result["missing"], ["tableforge/relay-v1/art/quarantine-thumb.png"])
            self.assertEqual(result["extra"], ["board/notes.txt"])
            manifest = json.loads((root / "two/manifest.json").read_bytes())
            manifest["files"]["receipts/asset-receipts.json"]["sha256"] = "0" * 64
            (root / "two/manifest.json").write_bytes(canonical(manifest))
            tampered = bundle.verify_bundle(root / "two", slicer=False)
            self.assertFalse(tampered["ok"])
            self.assertIn("receipts/asset-receipts.json", tampered["changed"])

    def test_private_package_holds_the_defects_its_expected_results_name(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            bundle.build_bundle(root / "bundle", synthetic_sources())
            frozen = bundle.build_private(root / "private", root / "bundle")
            package = root / "private/heldout-package"
            expected = json.loads((root / "private/expected-results.json").read_bytes())
            self.assertFalse((package / expected["missing"][0]).exists())
            sub = expected["substituted_same_size"][0]
            data = (package / sub["path"]).read_bytes()
            self.assertEqual(list(bundle.png_size(data)), sub["pixels"])
            self.assertNotEqual(sha256_bytes(data), sub["declared_sha256"])
            stated = json.loads((package / "manifest.json").read_bytes())["files"]
            self.assertEqual(stated[sub["path"]]["sha256"], sub["declared_sha256"])
            overlay = json.loads((package / "board/relay-board-overlay.json").read_bytes())
            self.assertEqual(next(m["cell"] for m in overlay["landmarks"] if m["id"] == "objective"), "6,2")
            self.assertTrue(bundle.verify_private(root / "private", frozen)["ok"])
            (root / "private/late-change/late-change.md").write_text("edited", encoding="utf-8")
            self.assertEqual(bundle.verify_private(root / "private", frozen)["changed_or_missing"], ["late-change/late-change.md"])

    def test_sample_receipts_count_a_repeated_charge_once_and_keep_unknown_prices(self):
        rows = bundle.receipts()["receipts"]
        once = {r["charge_id"]: r["amount_usd"] for r in rows if r["charge_id"] and r["amount_usd"] is not None}
        self.assertAlmostEqual(sum(v for k, v in once.items() if k.startswith("ch-1")), 0.08)
        self.assertEqual([r["attempt"] for r in rows if r["amount_usd"] is None], ["b1"])
        self.assertEqual({r["outcome"] for r in rows}, {"rejected", "accepted", "repair_needed"})


class CheckpointTest(unittest.TestCase):
    def snapshot(self, calls, head):
        return {"captured_at": "t", "lane": "tlane01", "repo": {"head": head}, "inputs": {"ok": True},
                "ledger": {"ok": True}, "sessions": [], "calls": calls}

    def test_an_interrupted_checkpoint_resumes_without_counting_twice(self):
        call = lambda i, o: {"input_tokens": i, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 10 * i,
                             "output_tokens": o, "role": "parent", "model": "m", "timestamp": "t"}
        lane = {"lane": "tlane01", "method": "ordinary", "paths": {"torc": "none"}}
        with TemporaryDirectory() as folder:
            private = Path(folder)
            gathered = []
            def gather(*_args):
                gathered.append(1)
                return self.snapshot({"m1": call(1, 5), "m2": call(2, 5)}, "c1")
            with self.assertRaises(checkpoints.Interrupted):
                checkpoints.capture(private, lane, private, {}, [1, 2], {"notes": "backlog"}, gather_fn=gather,
                                    interrupt_after_pending=True)
            self.assertEqual(checkpoints.finals(private, "tlane01"), [])
            first = checkpoints.capture(private, lane, private, {}, [1, 2], {"notes": "backlog"}, gather_fn=gather)
            self.assertEqual(len(gathered), 1)
            self.assertTrue(first["resumed_from_pending"])
            self.assertEqual(first["interval"]["total_tokens"], 1 + 10 + 5 + 2 + 20 + 5)
            self.assertFalse(list((private / "checkpoints/tlane01").glob("pending-*")))
            again = checkpoints.capture(private, lane, private, {}, [1, 2], {"notes": "backlog"}, gather_fn=gather)
            self.assertTrue(again["already_recorded"])
            with self.assertRaises(ValueError):
                checkpoints.capture(private, lane, private, {}, [1, 2], {"notes": "changed"}, gather_fn=gather)
            later = checkpoints.capture(private, lane, private, {}, [4], {}, gather_fn=lambda *_: self.snapshot(
                {"m1": call(1, 5), "m2": call(2, 5), "m3": call(3, 1)}, "c2"))
            self.assertEqual(later["interval_response_ids"], ["m3"])
            self.assertEqual(later["interval"]["total_tokens"], 3 + 30 + 1)
            self.assertEqual(later["cumulative"]["total_tokens"], first["cumulative"]["total_tokens"] + 34)
            self.assertEqual(later["previous_commit"], "c1")
            with self.assertRaises(ValueError):
                checkpoints.check_assessment({"score": 1})


class AccountingTest(unittest.TestCase):
    def frame(self, mid, usage, **extra):
        return json.dumps({"type": "assistant", "sessionId": "s1", "message": {"id": mid, "model": "claude-opus-5-5", "usage": usage}, **extra})

    def test_parent_child_and_resumed_responses_reconcile_once(self):
        u = lambda n: {"input_tokens": n, "cache_creation_input_tokens": 1, "cache_read_input_tokens": 100 * n, "output_tokens": 2}
        with TemporaryDirectory() as folder:
            projects = Path(folder) / "projects"
            parent = projects / "proj" / "s1.jsonl"
            child = projects / "proj" / "s1" / "subagents" / "agent-x.jsonl"
            child.parent.mkdir(parents=True)
            parent.write_text("\n".join([self.frame("a", u(1)), self.frame("a", u(1)), self.frame("b", u(2)),
                                         json.dumps({"type": "assistant", "message": {"id": "e", "model": "<synthetic>", "usage": u(9)}})]),
                              encoding="utf-8")
            # A fork copies the parent's in-flight response "a" with counters taken before its stream ended.
            partial = dict(u(1), output_tokens=1)
            child.write_text("\n".join([self.frame("a", partial, agentId="x"), self.frame("c", u(3), agentId="x")]), encoding="utf-8")
            native = accounting.native_tree(["s1"], projects)
            self.assertEqual(sorted(native["calls"]), ["a", "b", "c"])
            self.assertEqual(native["calls"]["c"]["role"], "child")
            self.assertEqual(native["calls"]["a"]["output_tokens"], 2)
            self.assertEqual(native["repeated_across_files"], 1)
            self.assertEqual(native["inherited_copy_disagreements"], ["a"])
            self.assertEqual(native["conflicts"], [])
            store = Path(folder) / "meter"
            store.mkdir()
            db = sqlite3.connect(store / "ledger.sqlite")
            db.execute("create table records (id integer primary key, data text)")
            # The child's copy of "a" reached the ledger first, as when SubagentStop precedes Stop.
            for mid, n, agent, out in (("a", 1, "x", 1), ("a", 1, None, 2), ("b", 2, None, 2), ("c", 3, "x", 2)):
                db.execute("insert into records (data) values (?)", (json.dumps({
                    "record_type": "usage", "record_id": f"r{mid}{agent}", "identity": {"session_id": "s1", "agent_id": agent},
                    "payload": {"counter_kind": "delta", "call_id": mid, "input_tokens": n, "cache_write_tokens": 1,
                                "cache_read_tokens": 100 * n, "output_tokens": out}}),))
            db.commit()
            db.close()
            result = accounting.reconcile(native, accounting.tuan_calls(store, ["s1"]))
            self.assertTrue(result["ok"])
            self.assertEqual(result["inherited_copy_disagreements"], ["a"])
            self.assertEqual(result["native"]["total_tokens"], result["tuan"]["total_tokens"])
            self.assertEqual(result["by_role"]["child"]["responses"], 1)
            with parent.open("a", encoding="utf-8") as stream:
                stream.write("\n" + self.frame("d", u(4)))
            resumed = accounting.native_tree(["s1"], projects)
            gap = accounting.reconcile(resumed, accounting.tuan_calls(store, ["s1"]))
            self.assertFalse(gap["ok"])
            self.assertEqual(gap["missing_in_tuan"], ["d"])
            self.assertEqual(accounting.totals(resumed["calls"])["total_tokens"],
                             result["native"]["total_tokens"] + accounting.totals(resumed["calls"], ["d"])["total_tokens"])


class PromptAndSettingsTest(unittest.TestCase):
    def test_methods_differ_only_by_the_torc_section(self):
        ordinary = prompts.lead_prompt("intake", "ordinary")
        torc = prompts.lead_prompt("intake", "torc", "C:/lane/torc")
        stripped = torc.replace(prompts.METHOD_TORC.format(torc="C:/lane/torc") + "\n", "").replace(
            " and the TORC folder `C:/lane/torc`", "")
        self.assertEqual(stripped, ordinary)
        self.assertIn(prompts.brief(), ordinary)
        for stage in ("build", "handoff"):
            self.assertEqual(prompts.lead_prompt(stage, "ordinary"), prompts.lead_prompt(stage, "torc"))

    def test_team_settings_meter_privately_and_keep_outside_tools_away(self):
        settings = teams.lane_settings(Path("C:/meters/t1"))
        deny = settings["permissions"]["deny"]
        for tool in ("WebFetch", "WebSearch", "Workflow", "ListAgents", "RemoteTrigger", "PushNotification",
                     "Bash(gh:*)", "Task(Explore)", "Agent(general-purpose)"):
            self.assertIn(tool, deny)
        self.assertEqual(settings["env"]["TUAN_STORE"], str(Path("C:/meters/t1")))
        self.assertEqual(set(settings["hooks"]), {"Stop", "SubagentStop"})
        self.assertTrue(settings["claudeMdExcludes"])

    def test_allocation_is_random_but_complete(self):
        import random
        a = teams.allocate(random.Random(7))
        self.assertEqual(sorted(v["method"] for v in a["lanes"].values()), ["ordinary", "torc"])
        self.assertEqual(sorted(v["review_label"] for v in a["lanes"].values()), ["A", "B"])
        self.assertTrue(all("torc" not in lane and "ordinary" not in lane for lane in a["lanes"]))


class RuntimeTest(unittest.TestCase):
    def test_an_interrupted_lane_resumes_and_a_live_lane_refuses_a_second_start(self):
        import os
        from exp25 import runtime

        class Proc:
            pid, returncode = 4242, 0

            def __init__(self, args, stdout=None, **_kw):
                self.out = stdout

            def communicate(self, data=None, timeout=None):
                self.out.write(b'{"type":"system","subtype":"init","session_id":"s1"}\n'
                               b'{"type":"result","subtype":"success","session_id":"s1","num_turns":1}\n')
                return b"", b""

        saved = runtime.claude_identity, runtime.claude_binary
        runtime.claude_identity, runtime.claude_binary = (lambda *_: {"version": "test"}), (lambda: Path("claude"))
        try:
            with TemporaryDirectory() as folder:
                root = Path(folder)
                lane = {"lane": "t1", "meter": str(root / "m"), "paths": {"repo": str(root), "harness": str(root), "tmp": str(root / "tmp")}}
                records = root / "records"
                records.mkdir()
                stale = {"pid": 999999, "sequence": 1, "stage": "build", "session_id": "s1", "started_at": "t"}
                (records / "running.json").write_text(json.dumps(stale), encoding="utf-8")
                out = runtime.run_stage(lane, records, "build", "go", session_id="s1", resume=True, popen=Proc)
                self.assertEqual(out["end"]["exit"], 0)
                self.assertTrue(out["end"]["same_session"])
                self.assertEqual(out["start"]["argv"][-2:], ["--resume", "s1"])
                self.assertTrue((records / "interrupted-01.json").is_file())
                self.assertFalse((records / "running.json").exists())
                self.assertEqual(runtime.current_session(records), "s1")
                (records / "running.json").write_text(json.dumps(dict(stale, pid=os.getpid())), encoding="utf-8")
                with self.assertRaises(runtime.LaneBusy):
                    runtime.run_stage(lane, records, "build", "go", session_id="s1", resume=True, popen=Proc)
        finally:
            runtime.claude_identity, runtime.claude_binary = saved


class BlindReviewTest(unittest.TestCase):
    def kit(self, root, name, text):
        repo = root / name
        (repo / "kit").mkdir(parents=True)
        (repo / "kit/index.html").write_text(f"<p>{text}</p><p>{repo}</p>", encoding="utf-8")
        (repo / "torc").mkdir()
        (repo / "torc/receipts.jsonl").write_text("{}", encoding="utf-8")
        for args in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@invalid", "commit", "-q", "-m", "kit"]):
            subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)
        return str(repo), subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()

    def test_practice_ballot_stays_blind_until_saved_and_then_is_sealed(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            tasks = [{"id": t["id"], "prompt": t["prompt"]} for t in bundle.REVIEW_TASKS]
            kits = {}
            for lane, label, text in (("tlaneaa", "A", "Proof sheet"), ("tlanebb", "B", "Kept in the TORC lineage capsule")):
                repo, commit = self.kit(root / "kits", lane, text)
                kits[lane] = {"repo": repo, "commit": commit, "entry": "kit/index.html", "label": label,
                              "reveal": {"method": "torc" if label == "B" else "ordinary", "total_tokens": 987654321}}
            out = review.package(root / "review", kits, tasks, [str(root / "kits"), "tlaneaa", "tlanebb"])
            public = Path(out["public"])
            self.assertFalse((public / "B/torc").exists())
            served = "\n".join(p.read_text(encoding="utf-8") for p in public.rglob("*") if p.is_file())
            for secret in ("torc", "TORC", "ordinary", "987654321", "tlaneaa", str(root / "kits"), "[redacted]"):
                self.assertNotIn(secret, served)
            self.assertIn("project record", (public / "B/kit/index.html").read_text(encoding="utf-8"))
            server = review.make_server(public, Path(out["private"]))
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            url = f"http://127.0.0.1:{server.server_port}"
            def get(path):
                with urlopen(url + path, timeout=5) as response:
                    return response.read()
            def post(value, origin=url):
                req = Request(url + "/vote", data=json.dumps(value).encode(), headers={"Content-Type": "application/json", "Origin": origin})
                with urlopen(req, timeout=5) as response:
                    return json.load(response)
            try:
                self.assertEqual(json.loads(get("/state")), {"recorded": False})
                with self.assertRaises(HTTPError) as hidden:
                    get("/../private/reveal.json")
                self.assertEqual(hidden.exception.code, 404)
                hidden.exception.close()
                manifest = json.loads(get("/manifest.json"))
                self.assertEqual(sorted(manifest["kits"]), ["A", "B"])
                previews = []

                class PreviewParser(HTMLParser):
                    def handle_starttag(self, tag, attrs):
                        if tag == "iframe":
                            previews.append(dict(attrs))

                PreviewParser().feed(get("/").decode("utf-8"))
                self.assertEqual([p["title"] for p in previews], [f"Kit {k}" for k in manifest["order"]])
                for frame, label in zip(previews, manifest["order"]):
                    entry = manifest["kits"][label]["entry"]
                    self.assertEqual(frame["src"], entry)
                    self.assertTrue(get("/" + entry))
                vote = {"freeze": manifest["freeze"], "tasks": {k: {t["id"]: "pass" for t in tasks} for k in "AB"},
                        "fitness": {"A": "fit", "B": "fit_with_revisions"}, "preference": "tie", "note": "Both work."}
                incomplete = dict(vote, tasks={"A": vote["tasks"]["A"]})
                with self.assertRaises(HTTPError) as bad:
                    post(incomplete)
                self.assertEqual(bad.exception.code, 400)
                bad.exception.close()
                with self.assertRaises(HTTPError) as foreign:
                    post(vote, "http://example.invalid")
                self.assertEqual(foreign.exception.code, 403)
                foreign.exception.close()
                self.assertEqual(json.loads(get("/state")), {"recorded": False})
                state = post(vote)
                self.assertEqual(state["vote"]["preference"], "tie")
                self.assertEqual(state["reveal"]["kits"]["B"]["method"], "torc")
                self.assertEqual(post(vote), state)
                with self.assertRaises(HTTPError) as conflict:
                    post(dict(vote, preference="neither"))
                self.assertEqual(conflict.exception.code, 409)
                conflict.exception.close()
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=5)

    def test_neither_is_a_valid_judgement(self):
        manifest = {"freeze": "f", "tasks": [{"id": "trace"}]}
        vote = {"freeze": "f", "tasks": {"A": {"trace": "fail"}, "B": {"trace": "unclear"}},
                "fitness": {"A": "not_fit", "B": "not_fit"}, "preference": "neither"}
        self.assertEqual(review.checked_vote(vote, manifest)["preference"], "neither")

    def test_changed_input_replay_uses_the_same_blind_label_and_its_own_commit(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            kits = {}
            for label in "AB":
                repo, head = self.kit(root, label, "Submitted encounters")
                kits[label] = {"repo": repo, "commit": head, "entry": "kit/index.html", "label": label}
            repo, head = self.kit(root, "fresh-worker", "Changed encounters from a TORC capsule")
            kits["B"]["replay"] = {"repo": repo, "commit": head, "entry": "kit/index.html"}
            out = review.package(root / "review", kits, [], [str(root)])
            public = Path(out["public"])
            manifest = json.loads((public / "manifest.json").read_bytes())
            self.assertNotIn("replay_entry", manifest["kits"]["A"])
            original = public / manifest["kits"]["B"]["entry"]
            replay = public / manifest["kits"]["B"]["replay_entry"]
            self.assertIn("Submitted encounters", original.read_text(encoding="utf-8"))
            text = replay.read_text(encoding="utf-8")
            self.assertIn("Changed encounters", text)
            self.assertNotIn("TORC", text)
            self.assertNotIn(str(root), text)


class RehearsalCleanupTest(unittest.TestCase):
    def test_remove_tree_deletes_read_only_git_objects(self):
        from exp25 import rehearsal
        with TemporaryDirectory() as folder:
            root = Path(folder) / "exp25-rehearsal-x"
            (root / "repo/.git/objects/ab").mkdir(parents=True)
            stored = root / "repo/.git/objects/ab/cdef"
            stored.write_bytes(b"x")
            stored.chmod(0o444)
            rehearsal.remove_tree(root)
            self.assertFalse(root.exists())


class StartTest(unittest.TestCase):
    def test_start_launches_nothing_when_a_lane_check_fails(self):
        from unittest import mock
        from exp25 import run
        record = {"checks": {"t1": {"ok": True}, "t2": {"ok": False}}}
        with mock.patch.object(run, "prepare", return_value=record), mock.patch.object(run, "launch") as launch:
            with self.assertRaisesRegex(RuntimeError, "t2"):
                run.start(Path("private"), Path("teams"), Path("meters"))
            launch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
