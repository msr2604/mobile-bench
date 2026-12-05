"""`review-bench`: the command line. A thin front door; the work happens in the modules.

Commands, in the order people need them:
  start      doctor, init, quickstart
  use        run, report, packs, validate
  improve    learn, lessons, trial, share, plan
  tasks      mine, mine-clean, build-task, full-diffs, ai-check, recheck, full-check, adjudicate, card, notices
  maintain   intake, leaderboard
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from review_bench.core import __version__


def _list(value: str | None) -> list[str] | None:
    return [v.strip() for v in value.split(",") if v.strip()] if value else None


def _model(args) -> str:
    from review_bench.core import config

    model = getattr(args, "model", None) or config.load()["defaults"]["model"]
    if not model:
        raise SystemExit("No model given. Pass --model, or run `review-bench init` to set a default.")
    return model


def _print_card(card: dict, path) -> None:
    t = card["totals"]
    print(f"\nRun card: {path}")
    def pct(x):
        return "-" if x is None else f"{x:.0%}"

    print(f"review score {pct(t.get('review_score'))}  bugs found {pct(t['recall'])}  serious {pct(t['high_severity_recall'])}  "
          f"bucket agreement {pct(t['bucket_agreement'])}  "
          f"false alarms/task {t['false_positives_per_task']:.2f}  parse failures {t['parse_failures']}  "
          f"({t['tasks']} tasks x {card['repeats']} repeats)")
    if t.get("clean_tasks"):
        print(f"correct approvals {pct(t['clean_pass_rate'])} ({t['clean_tasks']} clean tasks)")
    if card["repeats"] > 1:
        st = card["stability"]
        print(f"bugs found per repeat {', '.join(pct(x) for x in st['recall_by_repeat'])}; "
              f"unstable tasks: {', '.join(st['unstable_tasks']) or 'none'}")


# --- start -------------------------------------------------------------------------------------------------


def cmd_doctor(args) -> int:
    from review_bench.flows.setup import doctor

    checks = doctor()
    for ok, what, fix in checks:
        print(f"{'ok ' if ok else 'FIX'}  {what}" + ("" if ok else f"\n     -> {fix}"))
    blocking = [c for c in checks[:5] if not c[0]]
    print("\nReady: `review-bench quickstart`." if not blocking else "\nFix the items above, then run `review-bench doctor` again.")
    return 1 if blocking else 0


def cmd_init(args) -> int:
    from review_bench.flows.setup import init

    path = init({"model": args.model} if args.model else {}, interactive=not args.yes)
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
    for line in after_run(card, card.get("log_file")):
        print(line)
    print("Next: the full set with `review-bench run --split test` (3 attempts per task), then `review-bench report`.")
    return 0


# --- use ---------------------------------------------------------------------------------------------------


def cmd_run(args) -> int:
    from review_bench.core import config
    from review_bench.flows.loop import after_run
    from review_bench.runner.run import run

    defaults = config.load()["defaults"]
    card, path = run(_model(args), packs=args.packs, platform=args.platform, split=args.split or defaults["split"],
                     buckets=args.buckets, lessons=args.lessons or None, repeats=args.repeats or defaults["repeats"],
                     context=args.context or defaults["context"], ids=args.ids, exclude_licenses=args.exclude_licenses)
    _print_card(card, path)
    for line in after_run(card, card.get("log_file"), learn=not args.no_learn):
        print(line)
    print("Readable report: `review-bench report`")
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
    print(text + f"\nSaved: {out}")
    return 0


def cmd_packs(args) -> int:
    from collections import Counter

    from review_bench.core.packs import load_packs
    from review_bench.core.tasks import load_tasks

    counts = Counter(t["_pack"] for t in load_tasks())
    for p in load_packs().values():
        print(f"{p.id:<14} {p.name:<16} {'+'.join(p.platforms):<12} {counts[p.id]:>4} tasks")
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
    print(f"\n{len(problems)} problem(s) found" if problems else f"\nAll {len(tasks)} tasks valid")
    return 1 if problems else 0


def cmd_figures(args) -> int:
    from review_bench.core import runcard
    from review_bench.report.figures import bucket_heatmap, example_catch, tradeoff

    from review_bench.core.tasks import load_tasks

    n_tasks = len(load_tasks(split="test", context=args.context))
    latest: dict[str, dict] = {}
    for c in runcard.load_cards():
        sel = c.get("selection") or {}
        full = sel.get("split") == "test" and not any(sel.get(k) for k in ("packs", "platform", "buckets", "ids", "exclude_licenses"))
        # The task count guards against an older run that was rescored after the task set grew.
        if (full and (sel.get("context") or "diff") == args.context and c.get("variant") == "base" and c["repeats"] >= 3
                and not c.get("partial") and c.get("bench_version") == __version__ and c["totals"]["tasks"] == n_tasks):
            latest[c["model"]] = c  # cards load oldest first, so the newest full run per model wins
    if not latest:
        raise SystemExit("No full test-split runs with 3+ repeats yet: run `review-bench run --split test` first.")
    cards = list(latest.values())
    if args.table:
        from review_bench.report.figures import NAMES
        from review_bench.report.render import results_table

        print(results_table(cards, NAMES))
        return 0
    # Charts show one dot per model, at its High setting: a default-effort Claude run with a -high twin stays in the table only.
    cards = [c for c in cards if f'{c["model"]}-high' not in latest]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for mode in ("light", "dark"):
        (out / f"tradeoff-{mode}.svg").write_text(tradeoff(cards, mode), encoding="utf-8")
        (out / f"buckets-{mode}.svg").write_text(bucket_heatmap(cards, mode), encoding="utf-8")
    if args.example:
        from review_bench.core.tasks import load_tasks

        spec = json.loads(Path(args.example).read_text(encoding="utf-8"))
        task = next(t for t in load_tasks() if t["id"] == spec["task"])
        for mode in ("light", "dark"):
            (out / f"example-{mode}.svg").write_text(example_catch(task, spec["finding"], spec["meta"], mode), encoding="utf-8")
    print(f"Wrote figures for {len(cards)} model(s) to {out}")
    return 0


# --- improve -----------------------------------------------------------------------------------------------


def cmd_learn(args) -> int:
    from review_bench.core import runcard
    from review_bench.core.tasks import load_tasks
    from review_bench.learn.lessons import update_store
    from review_bench.learn.observe import observe

    s = update_store(observe(runcard.load_cards()), {t["id"] for t in load_tasks()})
    print(f"Lessons: {len(s['new'])} new, {len(s['updated'])} updated, {len(s['skipped'])} skipped, {len(s['retired'])} retired")
    for key in s["new"]:
        print(f"  new: {key}")
    for line in s["skipped"]:
        print(f"  skipped (not generic): {line}")
    return 0


def cmd_lessons(args) -> int:
    from review_bench.core import lessonfile
    from review_bench.core.paths import local_lessons_dir
    from review_bench.learn.lessons import set_status

    if args.action == "list":
        local = {x.id for x in lessonfile.load_all(local_lessons_dir())}
        for lesson in lessonfile.load_merged(status=args.status):
            where = "local" if lesson.id in local else "shipped"
            trials = f" trials {len(lesson.trials)}" if lesson.trials else ""
            print(f"{lesson.status:<9} {lesson.scope:<10} {where:<8} seen {lesson.seen:<3}{trials} {lesson.id}\n          {lesson.title}")
        return 0
    if not args.id:
        raise SystemExit(f"lessons {args.action} needs a lesson id")
    lesson = set_status(args.id, "accepted" if args.action == "accept" else "rejected")
    print(f"{lesson.id} -> {lesson.status}")
    return 0


def cmd_trial(args) -> int:
    from review_bench.core import config, lessonfile
    from review_bench.flows.loop import trial

    model = args.model or config.load()["loop"]["trial_model"] or _model(args)
    ids = _list(args.ids) or [x.id for x in lessonfile.load_merged(status="proposed") if x.scope == "reviewer"]
    if not ids:
        print("No proposed reviewer lessons to try.")
    base = None
    if ids:  # one base run shared by every trial
        from review_bench.runner.run import run

        base, _ = run(model, split="dev", repeats=args.repeats)
    for lesson_id in ids:
        r = trial(lesson_id, model, repeats=args.repeats, base=base)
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
    if args.submit:
        print(f"Opened: {bundle.submit(b, upstream)}")
    else:
        print(f"Preview only. Run `review-bench share --submit` to open an issue on {upstream}, or --out FILE to save it.")
    return 0


def cmd_plan(args) -> int:
    from review_bench.core.paths import runs_dir
    from review_bench.product.evidence import gather
    from review_bench.product.plan import make_plan

    text = make_plan(gather(), args.model)
    out = Path(args.out) if args.out else runs_dir() / "product" / f"plan-{date.today().isoformat()}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(text + f"\nSaved: {out}")
    return 0


# --- tasks -------------------------------------------------------------------------------------------------


def cmd_mine(args) -> int:
    from review_bench.mine.miner import candidates

    for bucket, sha, day, subject in candidates(args.repo, args.pack, args.since, _list(args.buckets)):
        print(f"{bucket}\t{sha}\t{day}\t{subject}")
    return 0


def cmd_mine_clean(args) -> int:
    from review_bench.mine.clean import candidates

    for sha, day, changed, files, subject in candidates(args.repo, args.pack, args.since, args.min_age_days,
                                                         limit=args.limit, path_prefix=args.path_prefix):
        print(f"{sha}\t{day}\t{changed} lines\t{len(files)} files\t{subject}")
    return 0


def cmd_build_task(args) -> int:
    from review_bench.core.packs import load_packs
    from review_bench.mine.build import append, build

    task, report = build(json.loads(Path(args.spec).read_text(encoding="utf-8")))
    print("\n".join(report))
    if args.check:
        print("Checked only; nothing written.")
        return 0
    out = Path(args.out) if args.out else load_packs()[task["framework"]].tasks_file
    append(task, out)
    print(f"Added to {out}")
    return 0


def cmd_ai_check(args) -> int:
    from review_bench.core.paths import runs_dir
    from review_bench.label import aicheck

    results = aicheck.run(args.model, split=args.split, ids=_list(args.ids), force=args.force)
    out = runs_dir() / "ai-check" / f"ai-check-{date.today().isoformat()}.json"
    aicheck.save_results(results, out)
    updated = aicheck.record(results, args.model)
    for r in results:
        print("\n".join(aicheck.describe(r)))
    print(f"\n{updated} task(s) updated; full results: {out}")
    return 0


def cmd_recheck(args) -> int:
    from review_bench.core.paths import runs_dir
    from review_bench.label import recheck

    tasks = recheck.select(split=args.split, ids=_list(args.ids), clean=args.clean, force=args.force)
    results = asyncio_run(recheck.check_all(args.model, tasks))
    out = runs_dir() / "recheck" / f"recheck-{date.today().isoformat()}.json"
    recheck.save_results(results, out)
    updated = recheck.record(results, args.model)
    for r in results:
        print("\n".join(recheck.describe(r)))
    done = [r for r in results if "match" in r]
    print(f"\n{sum(r['match'] for r in done)} of {len(done)} match; {updated} task(s) updated; full results: {out}")
    return 0


def cmd_full_check(args) -> int:
    from review_bench.core.paths import runs_dir
    from review_bench.core.tasks import load_tasks
    from review_bench.label import fullcheck

    tasks = [t for t in load_tasks(split=args.split, ids=_list(args.ids)) if t["input"].get("full_diff")
             and (args.force or not t["labels"].get("full_check"))]
    results = asyncio_run(fullcheck.check_all(args.model, args.second_model, tasks))
    out = runs_dir() / "full-check" / f"full-check-{date.today().isoformat()}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    for r in results:
        real = sum(1 for c in r.get("claims", []) if (c.get("second") or {}).get("real"))
        print(f"skipped   {r['id']}: {r['skipped']}" if "skipped" in r else f"{real}/{len(r['claims'])} real  {r['id']}")
    print(f"\n{fullcheck.record(results, args.model, args.second_model)} task(s) updated; full results: {out}")
    return 0


def asyncio_run(coro):
    import asyncio

    return asyncio.run(coro)


def cmd_adjudicate(args) -> int:
    import asyncio

    from review_bench.core.paths import runs_dir
    from review_bench.label import adjudicate

    out = Path(args.file) if args.file else runs_dir() / "adjudication" / f"clean-alarms-{date.today().isoformat()}.json"
    if args.apply:
        added, skipped = adjudicate.apply(json.loads(out.read_text(encoding="utf-8")))
        print(f"Added {added} real spot(s) to also_valid from {out}."
              + (f" Skipped {skipped} on test or held-out tasks: their keys change only with a new bench version." if skipped else ""))
        return 0
    if not args.logs:
        print("Give one or more .eval logs to judge, or --apply to apply a saved file.")
        return 2
    judged = asyncio.run(adjudicate.judge_all(args.model, adjudicate.collect(args.logs)))
    adjudicate.save(judged, out)
    from review_bench.flows.loop import record_judgments

    record_judgments(judged)  # also into the shared ledger, so `share` sends them
    for j in sorted(judged, key=lambda j: (j["verdict"], j["task"])):
        models = sorted({a["model"].split("/")[-1] for a in j["alarms"]})
        print(f"{j['verdict']:<8} {j.get('severity', ''):<6} {j['task']} {j['file'].split('/')[-1]}:{j['line']} "
              f"({len(j['alarms'])} alarms: {', '.join(models)}) - {j.get('note', '')}")
    counts = {v: sum(1 for j in judged if j["verdict"] == v) for v in ("real", "noise", "unjudged")}
    print(f"\n{len(judged)} spots: {counts}. Saved {out}. Read the real ones, then run with --apply.")
    return 0


def cmd_card(args) -> int:
    from review_bench.runner.run import card_from_file

    _, path = card_from_file(args.log, rescore=args.rescore)
    print(f"Run card: {path}")
    return 0 if args.no_learn else cmd_learn(args)


def cmd_full_diffs(args) -> int:
    from review_bench.core.tasks import rewrite_tasks
    from review_bench.mine.full import build_full

    def update(task: dict) -> bool:
        if task["origin"] != "mined":
            return False
        full, stats = build_full(task)
        print(f"{'full' if full else 'same':<5} {task['id']}: {stats['kept']} of {stats['files']} files, {stats['changed']} changed lines"
              + (f", {stats['noise']} noise and {stats['capped']} over the cap left out" if stats["noise"] or stats["capped"] else ""))
        if args.check or task["input"].get("full_diff") == full:
            return False
        if full:
            task["input"]["full_diff"] = full
        else:
            task["input"].pop("full_diff", None)
        return True

    changed = rewrite_tasks(update)
    print("Checked only; nothing written." if args.check else f"Updated {changed} task(s).")
    return 0


def cmd_notices(args) -> int:
    from review_bench.core.notices import render
    from review_bench.core.paths import ROOT

    path = ROOT / "THIRD_PARTY_NOTICES.md"
    path.write_text(render(), encoding="utf-8")
    print(f"Wrote {path}")
    return 0


# --- maintain ----------------------------------------------------------------------------------------------


def cmd_intake(args) -> int:
    from review_bench.community import intake
    from review_bench.community.leaderboard import build

    from review_bench.community.bundle import plain

    # Only the file name is stored with a submission: a full path would publish the sender's folders.
    items = [(json.loads(Path(f).read_text(encoding="utf-8")), args.reporter or "local", Path(f).name, None) for f in args.file or []]
    if args.from_issues:
        for issue in intake.open_issues(args.repo):
            b, reporter = intake.from_issue(issue)
            if b:
                items.append((b, reporter, f"issue #{issue['number']}", issue["number"]))
    for b, reporter, source, number in items:
        try:
            counts = intake.merge(b, reporter, source)
        except Exception as exc:  # noqa: BLE001 - one bad bundle from a stranger must not stop the others
            print(f"skipped {plain(source)}: {plain(exc, 400)}")
            continue
        print(f"merged {plain(source)} from {plain(reporter, 60)}: {counts}")
        if number and args.close:
            intake.close_issue(args.repo, number, counts)
    print(intake.promote())
    print(f"Leaderboard: {build()[1]}")
    return 0


def cmd_leaderboard(args) -> int:
    from review_bench.community.leaderboard import build

    print(build()[1].read_text(encoding="utf-8"))
    return 0


# --- parser ------------------------------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="review-bench", description="Mobile Review Bench: how well does an AI review mobile pull requests?",
        epilog="Start here: review-bench doctor -> review-bench init -> review-bench quickstart -> review-bench report",
    )
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    # start
    sub.add_parser("doctor", help="check that everything is ready").set_defaults(fn=cmd_doctor)
    it = sub.add_parser("init", help="write settings: default model and judge")
    it.add_argument("--model")
    it.add_argument("--yes", action="store_true", help="accept suggested values without asking")
    it.set_defaults(fn=cmd_init)
    qs = sub.add_parser("quickstart", help="first results in minutes: one real task per framework plus clean PRs")
    qs.add_argument("--model")
    qs.set_defaults(fn=cmd_quickstart)

    # use
    r = sub.add_parser("run", help="run the bench on a model; refreshes lessons afterwards")
    r.add_argument("--model", help="Inspect model name, e.g. claudecode/sonnet (default: from settings)")
    r.add_argument("--split", choices=["dev", "test", "heldout"], help="default: from settings (dev)")
    r.add_argument("--packs", help="comma list, e.g. compose,swiftui (default: all)")
    r.add_argument("--platform", choices=["android", "ios"])
    r.add_argument("--buckets", help="comma list of buckets")
    r.add_argument("--ids", help="comma list of task ids")
    r.add_argument("--exclude-licenses", help="skip tasks whose source licence is listed, e.g. AGPL-3.0")
    r.add_argument("--context", choices=["diff", "full", "repo"],
                   help="full: the whole PR instead of the trimmed diff; repo: the reviewer can read the app's code (claudecode/ models)")
    r.add_argument("--repeats", type=int, help="attempts per task, averaged (default: from settings, 3)")
    r.add_argument("--lessons", action="store_true", help="'learned' variant: add accepted reviewer lessons")
    r.add_argument("--no-learn", action="store_true", help="skip the lessons refresh after the run")
    r.set_defaults(fn=cmd_run)
    rp = sub.add_parser("report", help="readable summary of a run (default: the latest)")
    rp.add_argument("card", nargs="?")
    rp.add_argument("--out")
    rp.set_defaults(fn=cmd_report)
    fg = sub.add_parser("figures", help="SVG figures (light and dark) from the latest full test-split runs")
    fg.add_argument("--out", default="docs/images")
    fg.add_argument("--example", help="JSON file: {task, finding, meta} for the example figure")
    fg.add_argument("--table", action="store_true", help="print the README results table (with 95%% ranges) instead")
    fg.add_argument("--context", choices=["diff", "full", "repo"], default="diff", help="which runs to use (default: diff)")
    fg.set_defaults(fn=cmd_figures)
    sub.add_parser("packs", help="list framework packs").set_defaults(fn=cmd_packs)
    sub.add_parser("validate", help="check every pack and task").set_defaults(fn=cmd_validate)

    # improve
    sub.add_parser("learn", help="refresh proposed lessons from all run cards").set_defaults(fn=cmd_learn)
    ls = sub.add_parser("lessons", help="list, accept or reject lessons")
    ls.add_argument("action", choices=["list", "accept", "reject"])
    ls.add_argument("id", nargs="?")
    ls.add_argument("--status", choices=["proposed", "accepted", "rejected"])
    ls.set_defaults(fn=cmd_lessons)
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
    pl = sub.add_parser("plan", help="draft pain points, opportunities and the next-version plan")
    pl.add_argument("--model", help="let an agent write the plan from the evidence")
    pl.add_argument("--out")
    pl.set_defaults(fn=cmd_plan)

    # tasks
    m = sub.add_parser("mine", help="list candidate fix commits in a cloned app repo")
    m.add_argument("repo")
    m.add_argument("--pack", required=True)
    m.add_argument("--since", default="2025-01-01")
    m.add_argument("--buckets")
    m.set_defaults(fn=cmd_mine)
    mc = sub.add_parser("mine-clean", help="list candidate clean PRs (no later fix touched their files)")
    mc.add_argument("repo")
    mc.add_argument("--pack", required=True)
    mc.add_argument("--since", default="2024-01-01")
    mc.add_argument("--min-age-days", type=int, default=180)
    mc.add_argument("--limit", type=int, default=20)
    mc.add_argument("--path-prefix", default="", help="only files under this folder, e.g. mobile/")
    mc.set_defaults(fn=cmd_mine_clean)
    bt = sub.add_parser("build-task", help="build a mined task from a commit spec and show the labelled lines")
    bt.add_argument("spec", help="JSON spec; see review_bench/mine/build.py")
    bt.add_argument("--out", help="write here instead of the pack's tasks.jsonl")
    bt.add_argument("--check", action="store_true", help="validate and show lines without writing")
    bt.set_defaults(fn=cmd_build_task)
    ac = sub.add_parser("ai-check", help="have a model check answer keys against the fix commits")
    ac.add_argument("--model", default="claudecode/opus")
    ac.add_argument("--split", choices=["dev", "test", "heldout"])
    ac.add_argument("--ids", help="comma list of task ids")
    ac.add_argument("--force", action="store_true", help="re-check tasks that already have an ai_check")
    ac.set_defaults(fn=cmd_ai_check)
    rc = sub.add_parser("recheck", help="label mined tasks again blind (no key shown) and compare with the key")
    rc.add_argument("--model", default="claudecode/opus-high")
    rc.add_argument("--clean", action="store_true", help="re-check clean tasks (a clean search) instead of bug tasks")
    rc.add_argument("--split", choices=["dev", "test", "heldout"])
    rc.add_argument("--ids", help="comma list of task ids")
    rc.add_argument("--force", action="store_true", help="re-check tasks that already have a recheck")
    rc.set_defaults(fn=cmd_recheck)
    fc = sub.add_parser("full-check", help="find real problems in code only the full diff shows; confirmed ones become also_valid")
    fc.add_argument("--model", default="claudecode/opus-high", help="model that searches")
    fc.add_argument("--second-model", default="antigravity/gemini-4-hydrogen-high", help="model from another family that confirms")
    fc.add_argument("--split", choices=["dev", "test", "heldout"])
    fc.add_argument("--ids", help="comma list of task ids")
    fc.add_argument("--force", action="store_true", help="check tasks that already have a full_check")
    fc.set_defaults(fn=cmd_full_check)
    ad = sub.add_parser("adjudicate", help="judge alarms on clean tasks: real problem or noise")
    ad.add_argument("logs", nargs="*", help="Inspect .eval logs to read")
    ad.add_argument("--model", default="claudecode/fable")
    ad.add_argument("--apply", action="store_true", help="add the saved real spots to also_valid (dev tasks only)")
    ad.add_argument("--file", help="judgments file to write or apply (default: today's file in runs/adjudication/)")
    ad.set_defaults(fn=cmd_adjudicate)
    c = sub.add_parser("card", help="make a run card from an Inspect log (or rescore one after keys change)")
    c.add_argument("log")
    c.add_argument("--rescore", action="store_true", help="score the saved answers against the current answer keys")
    c.add_argument("--no-learn", action="store_true")
    c.set_defaults(fn=cmd_card)
    fd = sub.add_parser("full-diffs", help="store the whole PR (input.full_diff) in each mined task, for --context full")
    fd.add_argument("--check", action="store_true", help="show sizes without writing")
    fd.set_defaults(fn=cmd_full_diffs)
    sub.add_parser("notices", help="regenerate THIRD_PARTY_NOTICES.md from task sources").set_defaults(fn=cmd_notices)

    # maintain
    ik = sub.add_parser("intake", help="maintainers: merge shared bundles, apply cross-user rules, rebuild the leaderboard")
    ik.add_argument("--file", action="append", help="a bundle JSON file (repeatable)")
    ik.add_argument("--reporter", help="who sent --file bundles")
    ik.add_argument("--from-issues", action="store_true", help="read open issues that contain a bundle")
    ik.add_argument("--repo", default="msr2604/mobile-bench")
    ik.add_argument("--close", action="store_true", help="comment on and close merged issues")
    ik.set_defaults(fn=cmd_intake)
    sub.add_parser("leaderboard", help="rebuild leaderboard/LEADERBOARD.md from submissions").set_defaults(fn=cmd_leaderboard)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
