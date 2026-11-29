"""The repository is public. These tests pin what the validator refuses to publish.

Every sample is assembled at run time, so this file never contains text the
check itself would reject.
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.validate_repo import ROOT, validate_publication_hygiene

BS = chr(92)
NAME = "al" + "ice"
UUID = "01234567-89ab-" + "cdef-0123-456789abcdef"


def win_path(seps: int) -> str:
    sep = BS * seps
    return "C:" + sep + "Users" + sep + NAME + sep + "repo"


def check(files: dict[str, str | bytes]) -> list[str]:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for rel, body in files.items():
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(body, bytes):
                target.write_bytes(body)
            else:
                target.write_text(body, encoding="utf-8")
        return [finding.render() for finding in validate_publication_hygiene(root)]


class PublicationCheckTests(unittest.TestCase):
    def assertRejected(self, text: str, rule: str) -> None:
        rendered = check({"runs/run.json": "first line\n" + text + "\n"})
        self.assertEqual(1, len(rendered), rendered)
        self.assertIn(rule, rendered[0])
        self.assertIn("runs/run.json", rendered[0])
        self.assertIn("line 2", rendered[0])

    def assertAccepted(self, text: str) -> None:
        self.assertEqual([], check({"runs/run.json": text + "\n"}))

    def test_published_tree_passes(self) -> None:
        rendered = [finding.render() for finding in validate_publication_hygiene(ROOT)]
        self.assertEqual([], rendered, "\n".join(rendered))

    def test_user_name_in_a_windows_path_is_rejected_at_any_escaping_depth(self) -> None:
        for seps in (1, 2, 4, 8):
            with self.subTest(backslashes=seps):
                self.assertRejected(win_path(seps), "user name in a path")
        self.assertRejected("C:/" + "Users/" + NAME + "/repo", "user name in a path")

    def test_user_name_in_a_unix_home_or_project_folder_name_is_rejected(self) -> None:
        self.assertRejected("/" + "Users/" + NAME + "/repo", "user name in a path")
        self.assertRejected("/" + "home/" + NAME + "/repo", "user name in a path")
        self.assertRejected("projects/C--" + "Users-" + NAME + "-Desktop-repo", "user name in a path")

    def test_placeholder_user_folders_are_accepted(self) -> None:
        sep = BS * 2
        self.assertAccepted("C:" + sep + "Users" + sep + "user" + sep + "repo")
        self.assertAccepted("/" + "home/runner/work and /" + "Users/user/repo")
        self.assertAccepted("projects/C--" + "Users-user-Desktop-repo")

    def test_raw_session_identifier_is_rejected_and_its_digest_accepted(self) -> None:
        self.assertRejected('"session_id": "' + UUID + '"', "session identifier")
        escaped = BS + '"thread_id' + BS + '": ' + BS + '"' + UUID + BS + '"'
        self.assertRejected(escaped, "session identifier")
        self.assertAccepted('"session_id": "sha256:' + "ab" * 32 + '"')
        self.assertAccepted('"request_id": "' + UUID + '"')

    def test_private_network_address_is_rejected(self) -> None:
        for parts in (("10", "0", "1", "30"), ("192", "168", "1", "20"), ("172", "16", "5", "4")):
            with self.subTest(address=parts[0]):
                self.assertRejected("http://" + ".".join(parts) + ":8488/health", "private network address")
        self.assertAccepted("resolver 8.8.8.8, build 10.0.26300, release 110.0.1.30 and 172.15.0.1")

    def test_personal_mail_address_is_rejected(self) -> None:
        self.assertRejected(NAME + "@" + "gmail" + ".com", "personal mail address")
        self.assertAccepted("noreply@" + "example.com and reviewer@" + "relay-kit.invalid")

    def test_account_usage_line_is_rejected_until_redacted(self) -> None:
        event = '"type": "rate_limit' + '_event"'
        self.assertRejected("{" + event + ', "status": "allowed"}', "account usage state")
        self.assertAccepted("{" + event + ', "redacted": "Account usage state removed before publication."}')

    def test_secret_shaped_value_is_rejected(self) -> None:
        self.assertRejected("token gh" + "p_" + "a1B2" * 9, "secret-shaped value")
        self.assertRejected("-----BEGIN OPENSSH " + "PRIVATE KEY-----", "secret-shaped value")
        self.assertAccepted("a task-specific-instruction-following-benchmark-name stays readable")

    def test_finding_does_not_repeat_the_matched_value(self) -> None:
        rendered = check({"runs/run.json": win_path(2) + "\n" + win_path(2) + "\n"})
        self.assertEqual(1, len(rendered), rendered)
        self.assertNotIn(NAME, rendered[0])
        self.assertIn("2 match(es)", rendered[0])
        self.assertIn("line 1", rendered[0])

    def test_local_deny_list_literals_are_rejected_without_being_scanned_themselves(self) -> None:
        handle = "private" + "handle77"
        rendered = check(
            {
                ".vol/publication-denylist.txt": "# local only\n" + handle + "\n\n",
                "runs/run.json": '{"repo": "' + handle.upper() + '/model"}\n',
            }
        )
        self.assertEqual(1, len(rendered), rendered)
        self.assertIn("local deny-list", rendered[0])
        self.assertNotIn(handle, rendered[0].lower())

    def test_binary_files_and_local_only_folders_are_skipped(self) -> None:
        rendered = check(
            {
                "assets/image.bin": b"\x00\x01" + win_path(1).encode(),
                ".vol/private/notes.txt": win_path(1),
                ".claude/handoff.md": win_path(1),
            }
        )
        self.assertEqual([], rendered)


if __name__ == "__main__":
    unittest.main()
