"""EXP-0025 coordinator commands. Run `python cli.py --help` for the list; harness.md walks through them."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))

from exp25 import common  # noqa: E402
from utp_ballot import add_options, review as shared_review


def show(value) -> None:
    print(json.dumps(value, indent=2, ensure_ascii=False, default=str))


def pairs(values):
    out = {}
    for value in values or []:
        key, _, rest = value.partition("=")
        if not key or not rest:
            raise SystemExit(f"Expected LANE=VALUE, got {value!r}")
        out[key] = rest
    return out


def practice_kits(root: Path) -> dict:
    """Two tiny fixture kits in throwaway repositories, one of them mentioning its method."""
    kits = {}
    for lane, label, body in (("tpractice1", "A", "<p>Proof sheet: shrine and quarantine art.</p>"),
                              ("tpractice2", "B", "<p>Proof sheet. Decisions kept in the TORC lineage capsule.</p>")):
        repo = root / lane
        (repo / "kit").mkdir(parents=True)
        (repo / "kit/index.html").write_text(f"<!doctype html><title>Kit</title>{body}<p>{repo}</p>\n", encoding="utf-8")
        (repo / "notes").mkdir()
        (repo / "notes/torc-state.json").write_text("{}", encoding="utf-8")
        for args in (["init", "-q", "-b", "integration"], ["add", "."],
                     ["-c", "user.name=practice", "-c", "user.email=practice@invalid", "commit", "-q", "-m", "practice kit"]):
            subprocess.run(["git", "-C", str(repo), *args], check=True)
        commit = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        kits[lane] = {"repo": str(repo), "commit": commit, "entry": "kit/index.html", "label": label,
                      "reveal": {"method": "ordinary" if label == "A" else "torc", "total_tokens": None, "practice": True}}
    return kits


def serve(public, private, args, client=None):
    from exp25 import review
    state = shared_review("kits", public, private, review.checked_vote, once=args.once,
                          restore=args.restore_ballot, open_browser=not args.no_open, client=client)
    print(json.dumps(state), flush=True)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="EXP-0025 coordinator harness")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("freeze", help="Freeze the common bundle and the private package (once)")
    sub.add_parser("verify", help="Re-verify frozen inputs, TableForge sources and tool identities")
    sub.add_parser("preflight", help="Disposable transfer-and-resume qualification in both team setups")
    s = sub.add_parser("prepare", help="Randomly assign methods and create both team workspaces and meters")
    s.add_argument("--allow-unqualified", action="store_true", help="Skip the passing-preflight requirement")
    for name, text in (("start", "Prepare both teams, then launch both leads: the measured afternoon's first command"),
                       ("launch", "Start both leads on concepts and backlog")):
        s = sub.add_parser(name, help=text)
        s.add_argument("--timeout-minutes", type=float)
    s = sub.add_parser("continue", help="Resume leads with the build or handoff stage")
    s.add_argument("--stage", choices=["build", "handoff"], required=True)
    s.add_argument("--lane", action="append")
    s.add_argument("--timeout-minutes", type=float)
    s = sub.add_parser("release-change", help="Give the frozen late change to lanes that reached checkpoint 9")
    s.add_argument("--lane", action="append")
    s.add_argument("--timeout-minutes", type=float)
    s = sub.add_parser("integrator", help="Start a fresh integrator on the team's handoff and the held-out package")
    s.add_argument("--lane", required=True)
    s.add_argument("--commit", required=True)
    s.add_argument("--handoff", required=True, type=Path, help="File holding the team's handoff text")
    s.add_argument("--timeout-minutes", type=float)
    s = sub.add_parser("checkpoint", help="Record one or more of the twelve checkpoints for a lane")
    s.add_argument("--lane", required=True)
    s.add_argument("--number", type=int, action="append", required=True)
    s.add_argument("--assessment", type=Path, help="JSON with gates, decisions, repairs, interventions and open work")
    s = sub.add_parser("correct", help="Append a dated correction to a recorded checkpoint")
    s.add_argument("--lane", required=True)
    s.add_argument("--sequence", type=int, required=True)
    s.add_argument("--note", required=True)
    sub.add_parser("status", help="Lanes, sessions, locks and checkpoint table")
    sub.add_parser("account", help="Reconcile both lanes and compute the signed difference (private)")
    s = sub.add_parser("review-package", help="Build the anonymous review copies")
    s.add_argument("--entry", action="append", required=True, help="LANE=relative/path/to/entry.html")
    s.add_argument("--commit", action="append", help="LANE=commit (default: the lead repository's HEAD)")
    s.add_argument("--replay-entry", action="append", help="LANE=path to a changed-input app in the fresh integrator's committed tree")
    s = sub.add_parser("review-serve", help="Open the shared UTP review for a frozen package")
    s.add_argument("--dir", type=Path, help="Review folder (default: the latest package)")
    add_options(s)
    s.add_argument("--no-open", action="store_true")
    sub.add_parser("rehearse", help="Run every operator command in a throwaway root with a stand-in for claude")
    s = sub.add_parser("review-practice", help="Package two fixture kits and open a disposable UTP ballot")
    s.add_argument("--port", type=int, default=0, help=argparse.SUPPRESS)
    s.set_defaults(once=False, restore_ballot=None)
    s.add_argument("--no-open", action="store_true")
    s.add_argument("--no-serve", action="store_true")
    args = p.parse_args(argv)
    private = common.private_root()
    timeout = getattr(args, "timeout_minutes", None)
    timeout = timeout * 60 if timeout else None

    if args.cmd == "freeze":
        from exp25 import freeze
        show(freeze.freeze(private))
    elif args.cmd == "verify":
        from exp25 import freeze
        result = freeze.verify(private)
        show(result)
        return 0 if result["ok"] else 1
    elif args.cmd == "preflight":
        from exp25 import freeze, preflight
        report = preflight.run(private, common.team_root(), common.meter_root(), freeze.paths(private)["bundle"])
        show(preflight.summary(report))
        return 0 if report["ok"] else 1
    elif args.cmd == "prepare":
        from exp25 import run, teams
        record = run.prepare(private, common.team_root(), common.meter_root(), require_preflight=not args.allow_unqualified)
        print(teams.neutral_view(record))
    elif args.cmd == "start":
        from exp25 import run, teams
        result = run.start(private, common.team_root(), common.meter_root(), timeout)
        print(teams.neutral_view(result["prepared"]))
        show(result["launch"])
    elif args.cmd == "launch":
        from exp25 import run
        show(run.launch(private, timeout))
    elif args.cmd == "continue":
        from exp25 import run
        show(run.advance(private, args.stage, args.lane, timeout))
    elif args.cmd == "release-change":
        from exp25 import run
        show(run.release_change(private, args.lane, timeout))
    elif args.cmd == "integrator":
        from exp25 import run
        show(run.integrator(private, args.lane, args.commit, args.handoff, timeout))
    elif args.cmd == "checkpoint":
        from exp25 import run
        assessment = common.load_json(args.assessment) if args.assessment else None
        record = run.checkpoint(private, args.lane, args.number, assessment)
        show({k: record[k] for k in ("sequence", "key", "commit", "interval", "cumulative", "accounting_reconciled",
                                     "inputs_intact", "resumed_from_pending") if k in record} | {"already_recorded": record.get("already_recorded", False)})
    elif args.cmd == "correct":
        from exp25 import checkpoints
        show(checkpoints.correct(private, args.lane, args.sequence, args.note))
    elif args.cmd == "status":
        from exp25 import run
        show(run.status(private))
    elif args.cmd == "account":
        from exp25 import run
        show(run.account(private))
    elif args.cmd == "review-package":
        from exp25 import review, run
        s = run.state(private)
        entries, commits, replays = pairs(args.entry), pairs(args.commit), pairs(args.replay_entry)
        comparison = private / "accounting" / "comparison.json"
        totals = common.load_json(comparison)["lanes"] if comparison.is_file() else {}
        kits, forbidden = {}, [str(private), str(common.team_root()), str(common.meter_root())]
        for lane, info in s["teams"]["lanes"].items():
            repo = info["paths"]["repo"]
            commit = commits.get(lane) or subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
            kits[lane] = {"repo": repo, "commit": commit, "entry": entries[lane], "label": s["allocation"]["lanes"][lane]["review_label"],
                          "reveal": {"method": info["method"], "tokens": (totals.get(lane) or {}).get("native")}}
            if lane in replays:
                receiver = common.load_json(run.lane_dir(private, lane) / "integrator.json")["repo"]
                head = subprocess.check_output(["git", "-C", receiver, "rev-parse", "HEAD"], text=True).strip()
                kits[lane]["replay"] = {"repo": receiver, "commit": head, "entry": replays[lane]}
            forbidden += [lane, info["paths"]["base"]]
        out = private / "review" / common.utcnow().replace(":", "").replace("-", "")[:15]
        show(review.package(out, kits, common.load_json(private / "frozen/private/review-tasks.json")["tasks"], forbidden))
    elif args.cmd == "review-serve":
        folder = args.dir or sorted(p for p in (private / "review").glob("2*") if p.is_dir())[-1]
        serve(folder / "public", folder / "private", args)
    elif args.cmd == "rehearse":
        import tempfile
        from exp25 import rehearsal
        result = rehearsal.rehearse(private, Path(tempfile.mkdtemp(prefix="exp25-rehearsal-")), remove_on_pass=True)
        show(result)
        return 0 if result["ok"] else 1
    elif args.cmd == "review-practice":
        from exp25 import review
        base = private / "review-practice" / common.utcnow().replace(":", "").replace("-", "")[:15]
        kits = practice_kits(base / "kits")
        tasks = common.load_json(private / "frozen/private/review-tasks.json")["tasks"]
        forbidden = [str(base / "kits"), "tpractice1", "tpractice2"]
        result = review.package(base / "review", kits, tasks, forbidden)
        show(result)
        if not args.no_serve:
            from utp_practice import disposable_client
            with disposable_client() as practice:
                serve(Path(result["public"]), Path(result["private"]), args, client=practice)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
