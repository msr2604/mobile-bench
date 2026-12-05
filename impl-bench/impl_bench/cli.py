"""`impl-bench`: the command line.

  doctor     what this machine can run, and which agent CLIs are installed
  demo       a one-minute end-to-end check with a small demo task
  run        run an agent on tasks and score it with the hidden tests
  report     results of the latest runs as a Markdown table
  tasks      list tasks; `validate` checks every task file
  verify     check that a task is real: tests pass at the fix, fail at the base
  mine       find candidate tasks in a local clone
"""

from __future__ import annotations

import argparse
import json
import platform
import shutil
import sys
from collections import Counter
from pathlib import Path

from impl_bench.core import __version__


def _list(value: str | None) -> list[str] | None:
    return [v.strip() for v in value.split(",") if v.strip()] if value else None


def _agent(args):
    from impl_bench.agents.cli import Agent

    if args.agent == "command" and not args.command:
        raise SystemExit("--agent command needs --command, for example: --command 'my-agent --model {model} < {prompt_file}'")
    return Agent(kind=args.agent, model=args.model or "", shell=not args.no_shell, command=args.command or "",
                 timeout=args.timeout)


def _load_valid(allow: tuple[str, ...] = (), **selection) -> list[dict]:
    """The selected tasks, or a refusal when any has a problem: a task's commands and paths are used as written."""
    from impl_bench.core import tasks as T
    from impl_bench.core import toolchains

    problems: list[str] = []
    tasks = T.load_tasks(problems=problems, **selection)
    known = toolchains.names()
    problems += [f"{T.where(t)} {p}" for t in tasks for p in T.validate(t, known) if p not in allow]
    if problems:
        raise SystemExit("\n".join(problems) + f"\n\n{len(problems)} problem(s) in the task files; nothing was run. "
                         "`impl-bench validate` checks every task.")
    return tasks


def _run_and_print(tasks, args, selection) -> int:
    from impl_bench.agents.cli import available
    from impl_bench.report.render import card_summary
    from impl_bench.runner.run import run

    agent = _agent(args)
    if not available(agent.kind):
        raise SystemExit(f"The {agent.kind} command line tool is not installed. See docs/agents.md.")
    card, path = run(tasks, agent, attempts=args.attempts, jobs=args.jobs, only=_list(args.platform),
                     selection=selection, keep=args.keep)
    print(f"\n{card_summary(card)}\nRun card: {path}")
    return 1 if card["totals"]["errors"] else 0


def cmd_doctor(args) -> int:
    from impl_bench.agents.cli import BINARIES
    from impl_bench.core import toolchains

    print(f"impl-bench {__version__}, Python {platform.python_version()}, {platform.system()} {platform.machine()}")
    print(f"  {'ok ' if shutil.which('git') else 'MISSING'} git")
    print("\nToolchains (what tasks need):")
    for name, tc in toolchains.load().items():
        for p in tc.get("platforms", []):
            gaps = toolchains.missing(name, p)
            print(f"  {'ok     ' if not gaps else 'missing'} {name} on {p}" + (f": {', '.join(gaps)}" if gaps else ""))
    print("\nAgents:")
    for kind, binary in BINARIES.items():
        print(f"  {'ok     ' if shutil.which(binary) else 'missing'} {kind} ({binary})")
    print("  ok      command (any agent you can start from a shell)")
    return 0


def cmd_demo(args) -> int:
    return _run_and_print(_load_valid(split="demo"), args, {"split": "demo"})


def cmd_run(args) -> int:
    ids = _list(args.ids)
    tasks = _load_valid(framework=args.framework, split="all" if ids else args.split, ids=ids)
    if not tasks:
        raise SystemExit("No tasks match. `impl-bench tasks` lists them.")
    return _run_and_print(tasks, args, {"split": args.split, "framework": args.framework, "ids": ids,
                                        "platform": _list(args.platform)})


def cmd_report(args) -> int:
    from impl_bench.core import runcard
    from impl_bench.report.render import latest_per_agent, table

    cards = runcard.load_all()
    if not cards:
        print("No runs yet. Try `impl-bench demo --agent claude-code --model sonnet`.")
        return 0
    shown = cards if args.all else latest_per_agent(cards)
    if not shown:
        print("No full runs yet; `impl-bench report --all` also shows filtered and partial runs.")
        return 0
    print(table(shown))
    return 0


def cmd_tasks(args) -> int:
    from impl_bench.core.tasks import load_tasks, platforms

    problems: list[str] = []
    tasks = load_tasks(framework=args.framework, split=args.split or "all", problems=problems)
    for p in problems:
        print(p)
    for t in tasks:
        print(f"{t['id']:48} {t['framework']:14} {t['split']:8} {','.join(platforms(t)):16} "
              f"verified: {','.join(t['labels'].get('verified_on', [])) or '-'}")
    counts = Counter((t["framework"], t["split"]) for t in tasks)
    print(f"\n{len(tasks)} tasks: " + ", ".join(f"{fw}/{sp} {n}" for (fw, sp), n in sorted(counts.items())))
    return 0


def cmd_validate(args) -> int:
    from impl_bench.core.tasks import validate_all

    tasks, problems = validate_all()
    for p in problems:
        print(p)
    if problems:
        print(f"\n{len(problems)} problem(s) in {len(tasks)} tasks")
        return 1
    print(f"All {len(tasks)} tasks valid")
    return 0


def cmd_verify(args) -> int:
    from impl_bench.core import tasks as T
    from impl_bench.core import toolchains
    from impl_bench.verify.check import verify

    matches = _load_valid(split="all", ids=[args.task_id], allow=(T.NOT_VERIFIED,))  # verifying is how it gets there
    if not matches:
        raise SystemExit(f"No task {args.task_id!r}")
    task = matches[0]
    targets = _list(args.platform) or T.platforms(task)
    ok_all = True
    for p in targets:
        gaps = toolchains.missing(task["env"]["toolchain"], p)
        if gaps:
            print(f"{p}: skipped, this machine lacks {', '.join(gaps)}")
            ok_all = False
            continue
        report = verify(task, p, repeats=args.repeats)
        print(json.dumps(report, indent=2))
        ok_all &= report["verified"]
        if report["verified"] and args.record:
            T.rewrite(task["id"], lambda t, p=p: t["labels"].__setitem__(
                "verified_on", sorted(set(t["labels"].get("verified_on", [])) | {p})))
            print(f"recorded: verified on {p}")
    return 0 if ok_all else 1


def cmd_mine(args) -> int:
    from impl_bench.mine.candidates import draft, find

    found = find(Path(args.clone), args.framework, args.since, max_files=args.max_files, limit=args.limit)
    lines = [json.dumps(draft(c, args.framework, args.repo, args.license, args.app_dir), ensure_ascii=False)
             for c in found]
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
        print(f"{len(lines)} draft tasks written to {args.out}")
    else:
        print("\n".join(lines))
    return 0


def _agent_args(p) -> None:
    p.add_argument("--agent", default="claude-code", choices=["claude-code", "codex", "gemini", "command"])
    p.add_argument("--model", help="model name for the agent, e.g. sonnet, gpt-5.5, gemini-2.5-flash")
    p.add_argument("--command", help="for --agent command: a shell command; {prompt_file}, {model}, {workdir} are filled in")
    p.add_argument("--no-shell", action="store_true", help="agent may only read and edit files")
    p.add_argument("--attempts", type=int, default=1, help="attempts per task (default 1)")
    p.add_argument("--jobs", type=int, default=1, help="attempts in parallel (default 1)")
    p.add_argument("--platform", help="only these platforms, comma separated: android,ios,host")
    p.add_argument("--timeout", type=int, default=1800, help="seconds per agent attempt (default 1800)")
    p.add_argument("--keep", action="store_true", help="keep the checkouts for inspection")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="impl-bench", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="command_name", required=True)

    sub.add_parser("doctor", help="what this machine can run").set_defaults(fn=cmd_doctor)
    p = sub.add_parser("demo", help="one-minute end-to-end check")
    _agent_args(p)
    p.set_defaults(fn=cmd_demo)
    p = sub.add_parser("run", help="run an agent on tasks")
    _agent_args(p)
    p.add_argument("--split", default="test", help="dev, test or demo (default test)")
    p.add_argument("--framework", help="only one framework")
    p.add_argument("--ids", help="only these task ids, comma separated")
    p.set_defaults(fn=cmd_run)
    p = sub.add_parser("report", help="latest results as a table")
    p.add_argument("--all", action="store_true", help="every run, including filtered and partial ones")
    p.set_defaults(fn=cmd_report)
    p = sub.add_parser("tasks", help="list tasks")
    p.add_argument("--framework")
    p.add_argument("--split")
    p.set_defaults(fn=cmd_tasks)
    sub.add_parser("validate", help="check every task file").set_defaults(fn=cmd_validate)
    p = sub.add_parser("verify", help="check a task: tests pass at the fix and fail at the base")
    p.add_argument("task_id")
    p.add_argument("--platform", help="default: every platform the task lists")
    p.add_argument("--repeats", type=int, default=3, help="runs at the fix commit to catch flaky tests")
    p.add_argument("--record", action="store_true", help="write verified platforms into the task file")
    p.set_defaults(fn=cmd_verify)
    p = sub.add_parser("mine", help="find candidate tasks in a local clone")
    p.add_argument("--clone", required=True)
    p.add_argument("--framework", required=True, choices=["compose", "android_views", "swiftui", "uikit", "flutter",
                                                          "react_native"])
    p.add_argument("--repo", required=True, help="owner/name on GitHub")
    p.add_argument("--license", required=True, help="SPDX id of the repository's licence")
    p.add_argument("--app-dir", default="", help="app folder inside a monorepo")
    p.add_argument("--since", default="2026-01-01")
    p.add_argument("--max-files", type=int, default=5)
    p.add_argument("--limit", type=int, default=50)
    p.add_argument("--out", help="write drafts here instead of printing")
    p.set_defaults(fn=cmd_mine)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
