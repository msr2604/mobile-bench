"""`review-bench` command. The only place that wires modules together.

Each module also works on its own (see docs/architecture.md); this file just
gives them one front door.
"""

from __future__ import annotations

import argparse
import json
import os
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


def _model(args) -> str:
    from review_bench.core import config

    model = getattr(args, "model", None) or config.load()["defaults"]["model"]
    if not model:
        raise SystemExit("No model given. Pass --model, or run `review-bench init` to set a default.")
    return model


def _print_card(card: dict, path) -> None:
    t = card["totals"]
    print(f"\nRun card: {path}")
    print(f"bugs found {t['recall']:.0%}  serious {t['high_severity_recall']:.0%}  bucket agreement {t['bucket_agreement']:.0%}  "
          f"false alarms/task {t['false_positives_per_task']:.2f}  parse failures {t['parse_failures']}  "
          f"({t['tasks']} tasks x {card['repeats']} repeats)")
    if t.get("clean_tasks"):
        print(f"clean PRs: stays quiet on {t['clean_pass_rate']:.0%} ({t['clean_tasks']} tasks)")
    st = card["stability"]
    if card["repeats"] > 1:
        print(f"bugs found per repeat {', '.join(f'{x:.0%}' for x in st['recall_by_repeat'])}; "
              f"unstable tasks: {', '.join(st['unstable_tasks']) or 'none'}")


def cmd_run(args) -> int:
    from review_bench.core import config
    from review_bench.flows.loop import after_run
    from review_bench.runner.run import run

    cfg = config.load()
    model = _model(args)
    split = args.split or cfg["defaults"]["split"]
    repeats = args.repeats or cfg["defaults"]["repeats"]
    context = args.context or cfg["defaults"]["context"]
    args.event = {"packs": _list(args.packs) or [], "model_provider": model.split("/")[0]}
    card, path = run(model, packs=args.packs, platform=args.platform, split=split, buckets=args.buckets,
                     lessons=args.lessons or None, repeats=repeats, context=context, ids=args.ids,
                     exclude_licenses=args.exclude_licenses)
    args.event = {"packs": list(card.get("per_pack", {})), "model_provider": model.split("/")[0],
                  "tasks": card["totals"]["tasks"]}
    _print_card(card, path)
    for line in after_run(card, card.get("log_file"), cfg, learn=not args.no_learn):
        print(line)
    print("Readable report: `review-bench report`")
    return 0


def cmd_card(args) -> int:
    from review_bench.runner.run import card_from_file

    _, path = card_from_file(args.log, rescore=args.rescore)
    print(f"Run card: {path}")
    return cmd_learn(args) if not args.no_learn else 0


def cmd_lessons(args) -> int:
    from review_bench.core import lessonfile
    from review_bench.core.paths import local_lessons_dir
    from review_bench.learn import lessons

    if args.action == "list":
        local = {x.id for x in lessonfile.load_all(local_lessons_dir())}
        for lesson in lessonfile.load_merged(status=args.status):
            where = "local" if lesson.id in local else "shipped"
            trials = f" trials {len(lesson.trials)}" if lesson.trials else ""
            print(f"{lesson.status:<9} {lesson.scope:<10} {where:<8} seen {lesson.seen:<3}{trials} {lesson.id}\n          {lesson.title}")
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


def cmd_report(args) -> int:
    from review_bench.core import runcard
    from review_bench.core.paths import runs_dir
    from review_bench.report.render import leaderboard_rows, render

    if args.card:
        card = json.loads(Path(args.card).read_text(encoding="utf-8"))
    else:
        cards = runcard.load_cards()
        if not cards:
            raise SystemExit("No runs yet. Try `review-bench quickstart`.")
        card = max(cards, key=lambda c: c["created"])
    text = render(card, leaderboard_rows())
    out = Path(args.out) if args.out else runs_dir() / "reports" / f"{card['run_id']}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(text)
    print(f"Saved: {out}")
    return 0


def cmd_doctor(args) -> int:
    from review_bench.flows.setup import doctor

    checks = doctor()
    for ok, what, fix in checks:
        print(f"{'ok ' if ok else 'FIX'}  {what}" + ("" if ok else f"\n     -> {fix}"))
    blocking = [c for c in checks[:5] if not c[0]]
    print("\nReady: `review-bench quickstart`." if not blocking else "\nFix the items above, then run `review-bench doctor` again.")
    return 0 if not blocking else 1


def cmd_init(args) -> int:
    from review_bench.flows.setup import init

    answers = {k: v for k, v in {"model": args.model}.items() if v}
    path = init(answers, interactive=not args.yes)
    print(f"Saved settings: {path}\nNext: `review-bench quickstart`")
    return 0


def cmd_quickstart(args) -> int:
    from review_bench.flows.loop import after_run
    from review_bench.flows.setup import quickstart_ids
    from review_bench.report.render import leaderboard_rows, render
    from review_bench.runner.run import run

    model = _model(args)
    ids = quickstart_ids()
    print(f"Quickstart: {len(ids)} real tasks (one per framework, plus clean PRs) with {model}, 1 attempt each.")
    card, path = run(model, split="test", repeats=1, ids=",".join(ids))
    _print_card(card, path)
    print("\n" + render(card, leaderboard_rows()))
    for line in after_run(card, card.get("log_file"), learn=True):
        print(line)
    print("Next: the full set with `review-bench run --split test` (3 attempts per task), then `review-bench report`.")
    return 0


def cmd_trial(args) -> int:
    from review_bench.core import config, lessonfile
    from review_bench.flows.loop import trial

    model = args.model or config.load()["loop"]["trial_model"] or _model(args)
    ids = _list(args.ids) or [x.id for x in lessonfile.load_merged(status="proposed") if x.scope == "reviewer"]
    if not ids:
        print("No proposed reviewer lessons to try.")
        return 0
    for lesson_id in ids:
        r = trial(lesson_id, model, repeats=args.repeats)
        print(f"{lesson_id}: {r['outcome']} (bugs found {r['deltas']['recall']:+.0%}, false alarms/task {r['deltas']['noise_per_task']:+.2f})")
    return 0


def cmd_share(args) -> int:
    from review_bench.community import bundle
    from review_bench.core import config

    b = bundle.build(note=args.note or "", since=args.since)
    bad = bundle.problems(b)
    if bad:
        raise SystemExit("Bundle has problems: " + "; ".join(bad[:5]))
    print(f"This will share: {bundle.summary(b)}.")
    print("Only scores, generic lessons, trial results and judgments; no code, prompts, keys or paths.")
    if args.out:
        Path(args.out).write_text(json.dumps(b, indent=2) + "\n", encoding="utf-8")
        print(f"Saved {args.out}. Paste it into a new issue on GitHub, or run with --submit.")
        return 0
    upstream = args.repo or config.load()["community"]["upstream"]
    if not args.submit:
        print(f"Preview only. Run `review-bench share --submit` to open an issue on {upstream}, or --out FILE to save it.")
        return 0
    print(f"Opened: {bundle.submit(b, upstream)}")
    return 0


def cmd_intake(args) -> int:
    import shutil
    import subprocess

    from review_bench.community import intake
    from review_bench.community.leaderboard import build

    items = []
    for f in args.file or []:
        items.append((json.loads(Path(f).read_text(encoding="utf-8")), args.reporter or "local", f, None))
    if args.from_issues:
        gh = shutil.which("gh") or "gh"
        out = subprocess.run([gh, "issue", "list", "--repo", args.repo, "--state", "open", "--search", "review-bench-bundle in:body",
                              "--json", "number,author,body", "--limit", "100"], capture_output=True, text=True, check=True)
        for issue in json.loads(out.stdout):
            b, reporter = intake.from_issue(issue)
            if b:
                items.append((b, reporter, f"issue #{issue['number']}", issue["number"]))
    for b, reporter, source, number in items:
        try:
            counts = intake.merge(b, reporter, source)
            print(f"merged {source} from {reporter}: {counts}")
            if number and args.close:
                subprocess.run(["gh", "issue", "close", str(number), "--repo", args.repo, "--comment",
                                f"Merged by the weekly intake: {counts}. Thank you!"], check=False)
        except ValueError as exc:
            print(f"skipped {source}: {exc}")
    print(intake.promote())
    data, md = build()
    print(f"Leaderboard: {md}")
    return 0


def cmd_leaderboard(args) -> int:
    from review_bench.community.leaderboard import build

    data, md = build()
    print(md.read_text(encoding="utf-8"))
    return 0


def cmd_notices(args) -> int:
    from review_bench.core.notices import render
    from review_bench.core.paths import ROOT

    path = ROOT / "THIRD_PARTY_NOTICES.md"
    path.write_text(render(), encoding="utf-8")
    print(f"Wrote {path}")
    return 0


def cmd_maintainer(args) -> int:
    if args.action in ("schedule", "unschedule", "schedule-status"):
        import shutil
        import sys

        from review_bench.core.paths import ROOT
        from review_bench.maintainer import schedule

        if args.action == "schedule":
            print(schedule.install(sys.executable, str(ROOT), hour=args.hour, gh_bin=os.environ.get("GH_BIN") or shutil.which("gh")))
        elif args.action == "unschedule":
            print(schedule.uninstall())
        else:
            print(schedule.status())
        return 0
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
    p = argparse.ArgumentParser(
        prog="review-bench", description="Mobile Review Bench: how well does an AI review mobile pull requests?",
        epilog="Start here: review-bench doctor -> review-bench init -> review-bench quickstart -> review-bench report",
    )
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("packs", help="list framework packs").set_defaults(fn=cmd_packs)
    sub.add_parser("validate", help="check every pack and task").set_defaults(fn=cmd_validate)

    r = sub.add_parser("run", help="run the bench on a model, write a run card, update lessons")
    r.add_argument("--model", help="Inspect model name, e.g. claudecode/sonnet (default: from settings)")
    r.add_argument("--packs", help="comma list, e.g. compose,swiftui (default: all)")
    r.add_argument("--platform", choices=["android", "ios"])
    r.add_argument("--split", choices=["dev", "test", "heldout"], help="default: from settings (dev)")
    r.add_argument("--ids", help="comma list of task ids")
    r.add_argument("--exclude-licenses", help="skip tasks whose source licence is listed, e.g. AGPL-3.0")
    r.add_argument("--buckets", help="comma list of buckets")
    r.add_argument("--context", choices=["diff", "repo"],
                   help="repo: the reviewer can read the app's code at the PR commit (claudecode/ models)")
    r.add_argument("--repeats", type=int, help="attempts per task, averaged (default: from settings, 3)")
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

    sub.add_parser("doctor", help="check that everything is ready").set_defaults(fn=cmd_doctor)
    it = sub.add_parser("init", help="write settings (default model, judge, sharing)")
    it.add_argument("--model")
    it.add_argument("--yes", action="store_true", help="accept suggested values without asking")
    it.set_defaults(fn=cmd_init)
    qs = sub.add_parser("quickstart", help="first results in a few minutes: one real task per framework plus clean PRs")
    qs.add_argument("--model")
    qs.set_defaults(fn=cmd_quickstart)
    rp = sub.add_parser("report", help="readable summary of a run (default: the latest)")
    rp.add_argument("card", nargs="?")
    rp.add_argument("--out")
    rp.set_defaults(fn=cmd_report)
    tr = sub.add_parser("trial", help="try proposed reviewer lessons on the dev split; keep the ones that help")
    tr.add_argument("--ids", help="comma list of lesson ids (default: all proposed reviewer lessons)")
    tr.add_argument("--model")
    tr.add_argument("--repeats", type=int, default=3)
    tr.set_defaults(fn=cmd_trial)
    sh = sub.add_parser("share", help="share results, lessons and judgments with the project (preview first)")
    sh.add_argument("--submit", action="store_true", help="open an issue on the upstream repo with the gh CLI")
    sh.add_argument("--out", help="save the bundle to a file instead")
    sh.add_argument("--since", help="only runs created on or after this date (YYYY-MM-DD)")
    sh.add_argument("--note")
    sh.add_argument("--repo", help="upstream owner/name (default: from settings)")
    sh.set_defaults(fn=cmd_share)
    ik = sub.add_parser("intake", help="maintainers: merge shared bundles, apply cross-user rules, rebuild the leaderboard")
    ik.add_argument("--file", action="append", help="a bundle JSON file (repeatable)")
    ik.add_argument("--reporter", help="who sent --file bundles")
    ik.add_argument("--from-issues", action="store_true", help="read open issues that contain a bundle")
    ik.add_argument("--repo", default="msr2604/mobile-review-bench")
    ik.add_argument("--close", action="store_true", help="comment on and close merged issues")
    ik.set_defaults(fn=cmd_intake)
    sub.add_parser("leaderboard", help="rebuild leaderboard/LEADERBOARD.md from submissions").set_defaults(fn=cmd_leaderboard)

    sub.add_parser("notices", help="regenerate THIRD_PARTY_NOTICES.md from task sources").set_defaults(fn=cmd_notices)

    mt = sub.add_parser("maintainer", help="adoption snapshots and impact report (project owner)")
    mt.add_argument("action", choices=["collect", "report", "schedule", "unschedule", "schedule-status"])
    mt.add_argument("--hour", type=int, default=9, help="schedule: hour of day (local time)")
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
