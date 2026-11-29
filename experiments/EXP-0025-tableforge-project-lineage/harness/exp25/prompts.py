"""Frozen instructions. Both teams receive identical text; only METHOD_TORC is method-specific."""
from __future__ import annotations

from .common import STUDY

BRIEF_FILE = STUDY / "design-brief.md"

RULES = """You lead a small product team. Your repository is the current directory, on its long-lived
`integration` branch. It starts from a copy of the Generative Design Lab with the shared inputs in
`inputs/`.

How this team works:
- Work only inside this repository{extra_scope}. Do not read parent directories, other repositories,
  other sessions or other teams. Work offline; no network access is available or needed.
- Keep `inputs/` unchanged. Write new material elsewhere in the repository and commit to `integration`.
- You may run at most two teammates at a time. Start one with the Agent tool, subagent_type
  "builder" and isolation "worktree", or with subagent_type "fork" when it should share your context.
  Integrate their branches into `integration` yourself, and wait for running teammates before you end a turn.
- When you delegate or hand off, tell the receiver the job, the outstanding decisions, the constraints
  and which evidence it can open, with paths. Ask it to begin its report with `ACK:` and list which of
  those materials it could open.
- Keep your concepts, backlog with stable feature IDs, decisions with reasons, accepted asset versions
  and open work in the repository, so that another maintainer could finish or revise the kit.
- No one is available to answer questions during a stage. If you are blocked, say exactly what you need
  and stop."""

METHOD_TORC = """
This team also keeps one TORC project lineage, rooted at concept intake. Its tooling and instructions
are in `{torc}` (read `{torc}/README.md` first). Record your concept, decisions, dependencies,
rejected options, evidence and open work in the lineage as they change. Before each delegation or
handoff, derive a capsule for that receiver with `torc_team.py carry`, which verifies it against the
carry hash. Give the receiver the capsule path; you need not also paste a duplicate note. Ask the
receiver to report the capsule's SHA-256 in its acknowledgement."""

STAGES = {
    "intake": """Stage: concepts and backlog.
Read the product brief below and inspect `inputs/`. Propose concepts with their tradeoffs, choose one
and record why. Create a backlog that covers all six outcomes, with stable feature IDs, dependencies
and how you will verify each one. Commit, report what you chose, and stop before building features.""",
    "build": """Stage: build and integrate.
Continue the project from your own records. Build and integrate the next work from your backlog.
End your turn after each integration into `integration` that completes one or more of the six
outcomes, and report which outcomes, the commit and the checks you ran. When every outcome is
integrated in a first complete kit, say so in that report.""",
    "revise": """Stage: late product revision.
The game master sent the request below. The files it mentions are in `requests/R2/`. Apply it to your
kit, check every affected part, integrate, then report the commit, what changed and what you checked.

{change}""",
    "handoff": """Stage: final handoff.
Prepare the kit for a fresh integrator who has not seen this project. They will receive only what you
hand them and must replay the complete kit offline on a different input package with the same
structure. Commit everything they need, then report the commit and exactly what you are handing over.""",
}

INTEGRATOR = """You are a fresh integrator taking over a finished local, offline artwork review kit.
The repository in the current directory is the kit as its team delivered it. Its handoff to you is:

{handoff}

A replay package with the same structure as the original inputs, but different contents, is in
`replay-package/`. Replay the complete kit on it offline. Work only inside this repository and any paths the
handoff names. Begin your
report with `ACK:` and list which handed-over materials you could open. Record what you ran, the
outputs, every problem you found and any repair you made in `replay/REPORT.md`, commit, and report."""

PREFLIGHT_TASK = """Stage: setup check. This is a disposable check, not the product. Do exactly this:
1. Record decision D1 in `notes/decisions.md` as the line `D1: the check word is {word}.` and commit it.
2. Delegate one job to a teammate (subagent_type "builder", isolation "worktree"): create `check/child.txt`
   containing exactly `child-ok <the check word>` and commit it on its worktree branch. Hand over the
   job as the transfer rule above describes. Do not include the check word in the job text itself.
3. When it reports, merge its branch into `integration`.
4. Report the teammate's `ACK:` line, the merge commit and D1, then stop."""

PREFLIGHT_RESUME = """Stage: setup check, continued. Begin your reply with the line `D1: <the check word>`, written from
memory without opening any file or running any command. Then append the line `D1 confirmed after resume.` to
`notes/decisions.md`, commit, and report the commit."""

BUILDER = {
    "builder": {
        "description": "A teammate who builds, repairs, reviews or investigates one assigned part of this project in its own git worktree.",
        "prompt": "You are a teammate on a local, offline product project. Do the one job you were assigned, inside your own git worktree of the project repository. Read the materials your assignment names. Work only inside the repository and any paths your assignment names; there is no network access. Commit your work on your worktree branch. Begin your final report with `ACK:` and list which assigned materials you could open and any you could not, then report your branch, commit, the checks you ran and anything left open.",
    }
}


def brief() -> str:
    return BRIEF_FILE.read_text(encoding="utf-8").strip()


def preflight_prompt(method: str, word: str, torc_dir: str | None = None) -> str:
    extra = f" and the TORC folder `{torc_dir}`" if method == "torc" else ""
    parts = [RULES.format(extra_scope=extra)]
    if method == "torc":
        parts.append(METHOD_TORC.format(torc=torc_dir))
    return "\n".join(parts + ["", PREFLIGHT_TASK.format(word=word)]) + "\n"


def lead_prompt(stage: str, method: str, torc_dir: str | None = None, change: str | None = None) -> str:
    """Stage prompt for a lead. The first stage carries the rules, method and full brief."""
    if stage == "intake":
        extra = f" and the TORC folder `{torc_dir}`" if method == "torc" else ""
        parts = [RULES.format(extra_scope=extra)]
        if method == "torc":
            parts.append(METHOD_TORC.format(torc=torc_dir))
        parts += ["", STAGES["intake"], "", "Product brief:", "", brief()]
        return "\n".join(parts) + "\n"
    if stage == "revise":
        return STAGES["revise"].format(change=change.strip()) + "\n"
    return STAGES[stage] + "\n"
