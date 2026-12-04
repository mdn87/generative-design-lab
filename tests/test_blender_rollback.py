"""An undo claim requires an observed edit and independent measurements."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from blender_rollback import classify, read_observations, window_events


class RollbackTests(unittest.TestCase):
    def setUp(self):
        self.before = {"active":"Figure","objects":{
            "Figure":{"vertices_sha256":"original","world":[1],"modifiers":[{"name":"Recovery displacement","type":"DISPLACE"}]},
            "Companion":{"vertices_sha256":"other","world":[1],"modifiers":[]}}}
        self.applied = deepcopy(self.before)
        self.applied["objects"]["Figure"].update(vertices_sha256="changed",modifiers=[])

    def test_measured_rollback_requires_mutation_and_full_state_restoration(self):
        self.assertIs(classify(self.before,self.applied,self.before,[self.applied]),True)
        self.assertIsNone(classify(self.before,self.applied,self.before,[self.before]))
        self.assertIsNone(classify(self.before,self.applied,self.before,[]))
        self.assertIsNone(classify(self.before,self.before,self.before,[self.before]))
        restored_mesh_only = deepcopy(self.before)
        restored_mesh_only["active"]="Companion"
        self.assertIs(classify(self.before,self.applied,restored_mesh_only,[self.applied]),False)

    def test_persisting_partial_edit_is_evidence_even_without_an_undo_callback(self):
        self.assertIs(classify(self.before,self.applied,self.applied,[]),False)
        changed_companion = deepcopy(self.applied)
        changed_companion["objects"]["Companion"]["vertices_sha256"]="different"
        self.assertIsNone(classify(self.before,changed_companion,self.before,[changed_companion]))
        mixed_control = deepcopy(self.applied)
        mixed_control["objects"]["Figure"]["triangles_sha256"]="unexpected topology"
        self.assertIsNone(classify(self.before,mixed_control,self.before,[mixed_control]))

    def test_other_processes_callbacks_and_out_of_window_observations_are_excluded(self):
        gate = {"pid":412,"file":"target/start.blend","offset":20,"request_id":"current"}
        end = {"offset":40,"request_id":"current"}
        event = {"pid":412,"file":"target/start.blend","start_byte":21,"end_byte":33,
                 "request_id":"current","tick":-100,"event":"undo_pre","state":self.applied}
        unrelated = [dict(event,**change) for change in (
                     {"pid":123},{"file":"decoy/start.blend"},{"start_byte":19},{"end_byte":41},
                     {"request_id":"earlier"},{"event":"undo_post"})]
        self.assertEqual(window_events(gate,end,[*unrelated,event]),[self.applied])
        self.assertEqual(window_events(gate,dict(end,request_id="another"),[event]),[])

    def test_observation_spans_are_measured_from_the_original_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"events.jsonl"
            first = '{"event":"loaded","label":"é"}\r\n'.encode("utf-8")
            second = b'{"event":"undo_pre","start_byte":0,"end_byte":1}\n'
            path.write_bytes(first+second)
            records = read_observations(path)
            self.assertEqual([(r["start_byte"],r["end_byte"]) for r in records],
                             [(0,len(first)),(len(first),len(first+second))])

    def test_cli_rejects_a_rollback_claim_without_native_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"claim.txt").write_bytes(b"rolled back")
            (root/"manifest.json").write_text(json.dumps(dict(kind="rollback",schema_version=1,status="passed",
                    automatic_rollback=True,checks={},artifacts={"claim.txt":hashlib.sha256(b"rolled back").hexdigest()})),
                    encoding="utf-8")
            cli = Path(__file__).resolve().parents[1]/"scripts/blender_workflow.py"
            result = subprocess.run([sys.executable,str(cli),"verify",str(root)],capture_output=True,text=True)
            self.assertNotEqual(result.returncode,0)
            self.assertIn("Incomplete partial-edit recovery evidence",result.stderr)
