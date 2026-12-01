"""`review-bench` command. The only place that wires modules together.

Each module also works on its own (see docs/architecture.md); this file just
gives them one front door.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from review_bench.core import __version__


def _list(value: str | None) -> list[str] | None:
    return [v.strip() for v in value.split(",") if v.strip()] if value else None


def cmd_packs(args) -> int:
    from review_bench.core.packs import load_packs
    from review_bench.core.tasks import load_tasks

    counts: dict[str, int] = {}
    for t in load_tasks():
        counts[t["_pack"]] = counts.get(t["_pack"], 0) + 1
    for p in load_packs().values():
        print(f"{p.id:<14} {p.name:<16} {'+'.join(p.platforms):<12} {counts.get(p.id, 0):>4} tasks")
    return 0


def cmd_validate(args) -> int:
    from collections import Counter

    from review_bench.core.tasks import validate_all

    tasks, problems = validate_all()
    for line in problems:
        print(line)
    print("\nTasks per pack:", dict(Counter(t["_pack"] for t in tasks)))
    print("Defects per bucket:", dict(Counter(d["category"] for t in tasks for d in t["expected"]["defects"])))
    print("Tasks per split:", dict(Counter(t["split"] for t in tasks)))
    print("Label status:", dict(Counter(t["labels"].get("status", "draft") for t in tasks)))
    if problems:
        print(f"\n{len(problems)} problem(s) found")
        return 1
    print(f"\nAll {len(tasks)} tasks valid")
    return 0


def _task_ids() -> set[str]:
    from review_bench.core.tasks import load_tasks

    return {t["id"] for t in load_tasks()}


def cmd_learn(args) -> int:
    from review_bench.core import runcard
    from review_bench.learn.lessons import update_store
    from review_bench.learn.observe import observe

    summary = update_store(observe(runcard.load_cards()), _task_ids())
    print(f"Lessons: {len(summary['new'])} new, {len(summary['updated'])} updated, {len(summary['skipped'])} skipped, {len(summary['retired'])} retired")
    for key in summary["new"]:
        print(f"  new: {key}")
    for line in summary["skipped"]:
        print(f"  skipped (not generic): {line}")
    if getattr(args, "polish", None):
        from review_bench.learn.polish import polish

        print(json.dumps(polish(args.polish, _task_ids()), indent=1))
    return 0


def cmd_run(args) -> int:
    from review_bench.runner.run import run

    args.event = {"packs": _list(args.packs) or [], "model_provider": args.model.split("/")[0]}
    card, path = run(args.model, packs=args.packs, platform=args.platform, split=args.split,
                     buckets=args.buckets, lessons=args.lessons or None, repeats=args.repeats,
                     context=args.context)
    args.event = {"packs": list(card.get("per_pack", {})), "model_provider": args.model.split("/")[0],
                  "tasks": card["totals"]["tasks"]}
    t = card["totals"]
    print(f"\nRun card: {path}")
    print(f"recall {t['recall']:.0%}  high-severity recall {t['high_severity_recall']:.0%}  bucket agreement {t['bucket_agreement']:.0%}  "
          f"false positives/task {t['false_positives_per_task']}  parse failures {t['parse_failures']}  "
          f"({t['tasks']} tasks x {card['repeats']} repeats)")
    st = card["stability"]
    if card["repeats"] > 1:
        print(f"recall per repeat {', '.join(f'{x:.0%}' for x in st['recall_by_repeat'])}; "
              f"unstable tasks: {', '.join(st['unstable_tasks']) or 'none'}")
    if not args.no_learn:
        cmd_learn(args)
    return 0


def cmd_card(args) -> int:
    from review_bench.runner.run import card_from_file

    _, path = card_from_file(args.log, rescore=args.rescore)
    print(f"Run card: {path}")
    return cmd_learn(args) if not args.no_learn else 0


def cmd_lessons(args) -> int:
    from review_bench.core import lessonfile
    from review_bench.learn import lessons

    if args.action == "list":
        for lesson in lessonfile.load_all(status=args.status):
            print(f"{lesson.status:<9} {lesson.scope:<10} seen {lesson.seen:<3} {lesson.id}\n          {lesson.title}")
    elif args.action in ("accept", "reject"):
        lesson = lessons.set_status(args.id, "accepted" if args.action == "accept" else "rejected")
        print(f"{lesson.id} -> {lesson.status}")
    elif args.action == "export":
        text = lessons.export_markdown()
        if args.out:
            Path(args.out).write_text(text, encoding="utf-8")
            print(f"Wrote {args.out}")
        else:
            print(text)
    return 0


def cmd_plan(args) -> int:
    from datetime import date

    from review_bench.core.paths import runs_dir
    from review_bench.product.evidence import gather
    from review_bench.product.plan import make_plan

    snapshots = Path(args.snapshots).expanduser() if args.snapshots else None
    text = make_plan(gather(snapshots), args.model)
    out = Path(args.out) if args.out else runs_dir() / "product" / f"plan-{date.today().isoformat()}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(text)
    print(f"Saved: {out}")
    return 0


def cmd_mine(args) -> int:
    from review_bench.mine.miner import candidates

    for bucket, sha, day, subject in candidates(args.repo, args.pack, args.since, _list(args.buckets)):
        print(f"{bucket}\t{sha}\t{day}\t{subject}")
    return 0


def cmd_build_task(args) -> int:
    from review_bench.core.packs import load_packs
    from review_bench.mine.build import append, build

    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    task, report = build(spec)
    print("\n".join(report))
    if args.check:
        print("Checked only; nothing written.")
        return 0
    out = Path(args.out) if args.out else load_packs()[task["framework"]].tasks_file
    append(task, out)
    print(f"Added to {out}")
    return 0


def cmd_ai_check(args) -> int:
    from datetime import date

    from review_bench.core.paths import runs_dir
    from review_bench.label import aicheck

    results = aicheck.run(args.model, split=args.split, ids=_list(args.ids), force=args.force)
    out = runs_dir() / "ai-check" / f"ai-check-{date.today().isoformat()}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    earlier = json.loads(out.read_text(encoding="utf-8")) if out.exists() else []
    merged = {r["id"]: r for r in earlier} | {r["id"]: r for r in results if "verdict" in r or r["id"] not in {e["id"] for e in earlier}}
    out.write_text(json.dumps(list(merged.values()), indent=2) + "\n", encoding="utf-8")
    updated = aicheck.record(results, args.model)
    for r in results:
        if "skipped" in r:
            print(f"skipped   {r['id']}: {r['skipped']}")
        else:
            print(f"{r['verdict']:<9} {r['id']}: {r.get('summary', '')}")
            if r["verdict"] == "disagree" and "defects_found" in r:
                for d in r["defects_found"]:
                    print(f"          found {d.get('severity')} at {d.get('file', '').split('/')[-1]}:{d.get('line')} - {d.get('why', '')}")
            elif r["verdict"] == "disagree":
                for d in r["defects"]:
                    flags = [k for k in ("matches_fix", "real_bug", "visible_in_diff", "bucket_ok") if not d.get(k)]
                    if flags:
                        print(f"          defect {d.get('index')}: not {', '.join(flags)} - {d.get('note', '')}")
                for p in r.get("also_valid_problems") or []:
                    print(f"          also_valid: {p}")
    print(f"\n{updated} task(s) updated; full results: {out}")
    return 0


def cmd_mine_clean(args) -> int:
    from review_bench.mine.clean import candidates

    for sha, day, changed, files, subject in candidates(args.repo, args.pack, args.since, args.min_age_days,
                                                         limit=args.limit, path_prefix=args.path_prefix):
        print(f"{sha}\t{day}\t{changed} lines\t{len(files)} files\t{subject}")
    return 0


def cmd_adjudicate(args) -> int:
    import asyncio
    from datetime import date

    from review_bench.core.paths import runs_dir
    from review_bench.label import adjudicate

    out = runs_dir() / "adjudication" / f"clean-alarms-{date.today().isoformat()}.json"
    if args.apply:
        judged = json.loads(out.read_text(encoding="utf-8"))
        print(f"Added {adjudicate.apply(judged)} real spot(s) to also_valid from {out}")
        return 0
    spots = adjudicate.collect(args.logs)
    judged = asyncio.run(adjudicate.judge_all(args.model, spots))
    adjudicate.save(judged, out)
    for j in sorted(judged, key=lambda j: (j["verdict"], j["task"])):
        models = sorted({a["model"].split("/")[-1] for a in j["alarms"]})
        print(f"{j['verdict']:<8} {j.get('severity', ''):<6} {j['task']} {j['file'].split('/')[-1]}:{j['line']} "
              f"({len(j['alarms'])} alarms: {', '.join(models)}) - {j.get('note', '')}")
    counts = {v: sum(1 for j in judged if j["verdict"] == v) for v in ("real", "noise", "unjudged")}
    print(f"\n{len(judged)} spots: {counts}. Saved {out}. Read the real ones, then run with --apply.")
    return 0


def cmd_maintainer(args) -> int:
    if args.action == "collect":
        from review_bench.maintainer.collect import collect

        path = collect()
        snap = json.loads(path.read_text(encoding="utf-8"))
        print(f"Snapshot: {path}\nSummary: {snap['summary']}")
        for name, err in snap["errors"].items():
            print(f"  {name} failed: {err}")
    else:
        from review_bench.maintainer.report import build

        print(build().read_text(encoding="utf-8"))
    return 0


def cmd_usage(args) -> int:
    from review_bench.usage import ping

    if args.action in ("on", "off"):
        ping.set_consent(args.action == "on", args.endpoint)
    s = ping.load()
    consent = {"yes": "on", "no": "off", None: "not asked yet"}[s["consent"]]
    print(f"usage events: {consent}; endpoint: {ping.endpoint(s) or 'none'}; "
          f"sending now: {ping.active()}" + (f" (blocked: {ping.blocked()})" if ping.blocked() else ""))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="review-bench", description="Mobile Review Bench")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("packs", help="list framework packs").set_defaults(fn=cmd_packs)
    sub.add_parser("validate", help="check every pack and task").set_defaults(fn=cmd_validate)

    r = sub.add_parser("run", help="run the bench on a model, write a run card, update lessons")
    r.add_argument("--model", required=True, help="Inspect model name, e.g. anthropic/claude-sonnet-5-5")
    r.add_argument("--packs", help="comma list, e.g. compose,swiftui (default: all)")
    r.add_argument("--platform", choices=["android", "ios"])
    r.add_argument("--split", default="dev", choices=["dev", "test", "heldout"])
    r.add_argument("--buckets", help="comma list of buckets")
    r.add_argument("--context", default="diff", choices=["diff", "repo"],
                   help="repo: the reviewer can read the app's code at the PR commit (claudecode/ models)")
    r.add_argument("--repeats", type=int, default=3, help="attempts per task, averaged (default 3)")
    r.add_argument("--lessons", action="store_true", help="'learned' variant: add accepted reviewer lessons")
    r.add_argument("--no-learn", action="store_true", help="skip the lessons update after the run")
    r.set_defaults(fn=cmd_run)

    c = sub.add_parser("card", help="make a run card from an Inspect log you ran yourself")
    c.add_argument("log")
    c.add_argument("--no-learn", action="store_true")
    c.add_argument("--rescore", action="store_true", help="score the saved answers against the current answer keys")
    c.set_defaults(fn=cmd_card)

    lr = sub.add_parser("learn", help="refresh proposed lessons from all run cards")
    lr.add_argument("--polish", metavar="MODEL", help="let a model reword proposed lessons")
    lr.set_defaults(fn=cmd_learn)

    ls = sub.add_parser("lessons", help="list, accept, reject or export lessons")
    ls.add_argument("action", choices=["list", "accept", "reject", "export"])
    ls.add_argument("id", nargs="?")
    ls.add_argument("--status", choices=["proposed", "accepted", "rejected"])
    ls.add_argument("--out")
    ls.set_defaults(fn=cmd_lessons)

    pl = sub.add_parser("plan", help="draft pain points, opportunities and the next-version plan")
    pl.add_argument("--model", help="let an agent write the plan from the evidence")
    pl.add_argument("--snapshots", help="maintainer snapshots folder to include adoption data")
    pl.add_argument("--out")
    pl.set_defaults(fn=cmd_plan)

    m = sub.add_parser("mine", help="list candidate fix commits in a cloned app repo")
    m.add_argument("repo")
    m.add_argument("--pack", required=True)
    m.add_argument("--since", default="2025-01-01")
    m.add_argument("--buckets")
    m.set_defaults(fn=cmd_mine)

    bt = sub.add_parser("build-task", help="build a mined task from a commit spec and show the labelled lines")
    bt.add_argument("spec", help="JSON spec; see review_bench/mine/build.py")
    bt.add_argument("--out", help="write here instead of the pack's tasks.jsonl")
    bt.add_argument("--check", action="store_true", help="validate and show lines without writing")
    bt.set_defaults(fn=cmd_build_task)

    ac = sub.add_parser("ai-check", help="have a model check answer keys against the fix commits (labelling step 3)")
    ac.add_argument("--model", default="claudecode/opus")
    ac.add_argument("--split", choices=["dev", "test", "heldout"])
    ac.add_argument("--ids", help="comma list of task ids")
    ac.add_argument("--force", action="store_true", help="re-check tasks that already have an ai_check")
    ac.set_defaults(fn=cmd_ai_check)

    mc = sub.add_parser("mine-clean", help="list candidate clean PRs (no later fix touched their files)")
    mc.add_argument("repo")
    mc.add_argument("--pack", required=True)
    mc.add_argument("--since", default="2024-01-01")
    mc.add_argument("--min-age-days", type=int, default=180)
    mc.add_argument("--limit", type=int, default=20)
    mc.add_argument("--path-prefix", default="", help="only files under this folder, e.g. mobile/")
    mc.set_defaults(fn=cmd_mine_clean)

    ad = sub.add_parser("adjudicate", help="judge alarms on clean tasks: real problem or noise")
    ad.add_argument("logs", nargs="*", help="Inspect .eval logs to read")
    ad.add_argument("--model", default="claudecode/fable")
    ad.add_argument("--apply", action="store_true", help="add the saved real spots to also_valid")
    ad.set_defaults(fn=cmd_adjudicate)

    mt = sub.add_parser("maintainer", help="adoption snapshots and impact report (project owner)")
    mt.add_argument("action", choices=["collect", "report"])
    mt.set_defaults(fn=cmd_maintainer)

    u = sub.add_parser("usage", help="anonymous usage events: asked once, default off")
    u.add_argument("action", choices=["on", "off", "status"])
    u.add_argument("--endpoint", help="OTLP/HTTP base URL (the relay); /v1/logs is added")
    u.set_defaults(fn=cmd_usage)
    return p


NO_USAGE_EVENT = {"usage", "maintainer"}  # settings and owner-only commands are never counted


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.cmd == "lessons" and args.action in ("accept", "reject") and not args.id:
        print("lessons accept/reject needs an id", file=sys.stderr)
        return 2
    if args.cmd in NO_USAGE_EVENT:
        return args.fn(args)

    import time

    from review_bench.usage import ping

    ping.ask_once()
    started, code = time.time(), 1
    try:
        code = args.fn(args)
        return code
    finally:
        ping.send(ping.build_event(
            __version__, args.cmd, code == 0, duration_s=round(time.time() - started, 1), **getattr(args, "event", {}),
        ))


if __name__ == "__main__":
    sys.exit(main())
