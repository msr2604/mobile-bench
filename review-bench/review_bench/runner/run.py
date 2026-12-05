"""Run the bench and turn an Inspect log into a run card."""

from __future__ import annotations

from pathlib import Path

from review_bench.core import runcard


def card_from_log(log, rescore: bool = False) -> dict:
    """Build a run card from an Inspect EvalLog (returned by eval() or read from disk).

    rescore: score the saved reviewer answers again against the current answer keys (after keys
    gain also_valid, alt_lines, ...), instead of using the scores stored in the log."""
    from review_bench.core import scoring
    from review_bench.core.tasks import load_tasks

    keys = {t["id"]: t["expected"] for t in load_tasks()} if rescore else {}
    results, resolved, unscored = [], set(), 0
    for sample in log.samples or []:
        resolved.update(((sample.output.metadata or {}).get("resolved_models") or []) if sample.output else [])
        if not sample.scores:
            unscored += 1
            continue
        score = next(iter(sample.scores.values()))
        meta = sample.metadata or {}
        detail = score.metadata or {}
        if rescore and str(sample.id) in keys and sample.output:
            key = keys[str(sample.id)]
            findings, ok = scoring.parse_findings(sample.output.completion)
            detail = scoring.score(key["defects"], findings, ok, also_valid=key.get("also_valid", []))
            meta = {**meta, "expected_buckets": [d["category"] for d in key["defects"]],
                    "expected_severities": [d["severity"] for d in key["defects"]]}
        results.append(
            {
                "task_id": str(sample.id),
                "repeat": getattr(sample, "epoch", 1) or 1,
                "pack": meta.get("pack"),
                "split": meta.get("split"),
                "origin": meta.get("origin"),
                "review_s": review_seconds(sample),
                "expected_buckets": meta.get("expected_buckets", []),
                "expected_severities": meta.get("expected_severities", []),
                **{k: detail.get(k) for k in (
                    "found", "missed", "bucket_agreed", "bucket_mismatches", "high_total", "high_found", "false_positives", "also_valid_found",
                    "false_positive_buckets", "near_misses", "parsed_ok", "clean_pass",
                )},
            }
        )
    task_meta = log.eval.task_args or {}
    tokens = None
    if log.stats and log.stats.model_usage:
        tokens = {m: {"input": u.input_tokens, "output": u.output_tokens} for m, u in log.stats.model_usage.items()}
    duration = None
    if log.stats and log.stats.started_at and log.stats.completed_at:
        from datetime import datetime

        duration = round((datetime.fromisoformat(log.stats.completed_at) - datetime.fromisoformat(log.stats.started_at)).total_seconds(), 1)
    meta = {
        "model": log.eval.model,
        "eval_id": log.eval.eval_id,
        "variant": "learned" if (task_meta.get("lessons") or task_meta.get("lesson_ids")) else "base",
        "selection": {**{k: task_meta.get(k) for k in ("packs", "platform", "split", "buckets", "ids", "exclude_licenses")},
                      "context": task_meta.get("context") or "diff"},
        "duration_s": duration,
        "tokens": tokens,
        "repeats": (log.eval.config.epochs if log.eval.config and log.eval.config.epochs else 1),
    }
    card = runcard.build_card(meta, results)
    ran_on = (getattr(log.eval, "metadata", None) or {}).get("bench_version")
    if ran_on and not rescore:  # the bench the reviewer actually saw, not the one installed when the card is built
        card["bench_version"] = ran_on
    if resolved:
        card["resolved_models"] = sorted(resolved)
    cfg = log.eval.config
    # A run limited to some samples, stopped early, or with samples that never got a score, is not a full run.
    incomplete = len(results) != card["totals"]["tasks"] * card["repeats"]
    if (cfg and (cfg.limit or cfg.sample_id)) or unscored or incomplete or getattr(log, "status", "success") != "success":
        card["partial"] = True
    return card


def run(model: str, runs_dir: Path | None = None, log_dir: str | None = None, repeats: int = 3,
        **task_args) -> tuple[dict, Path]:
    """Run one eval; every task is attempted `repeats` times. task_args: packs, platform, split, buckets, lessons."""
    from inspect_ai import eval as inspect_eval

    from review_bench.runner import (
        claude_code,  # registers the claudecode/ model provider
        antigravity,  # registers the antigravity/ model provider
    )
    from review_bench.runner.inspect_task import review_bench

    args = {k: v for k, v in task_args.items() if v is not None}
    # Inspect's adaptive concurrency ignores a provider's own limit, so set it explicitly for the CLI provider.
    cli_limits = {"claudecode/": claude_code.MAX_CONNECTIONS, "antigravity/": antigravity.MAX_CONNECTIONS}
    limit = {"max_connections": n for prefix, n in cli_limits.items() if model.startswith(prefix)}
    logs = inspect_eval(review_bench(**args), model=model, log_dir=log_dir, display="plain", epochs=repeats, **limit)
    log = logs[0]
    if log.status != "success":
        raise RuntimeError(f"eval did not finish: {log.status} {log.error.message if log.error else ''}")
    log.eval.task_args = {**(log.eval.task_args or {}), **args}
    card = card_from_log(log)
    card["log_file"] = log.location  # local only; never shared
    return card, runcard.write_card(card, runs_dir)


def card_from_file(path: str, runs_dir: Path | None = None, rescore: bool = False) -> tuple[dict, Path]:
    """For people who ran `inspect eval` themselves, or to rescore a run after answer keys changed."""
    from inspect_ai.log import read_eval_log

    card = card_from_log(read_eval_log(path), rescore=rescore)
    if rescore:
        card["rescored"] = True
    return card, runcard.write_card(card, runs_dir)


def review_seconds(sample) -> float | None:
    """Time the reviewer spent on this sample, minus any time a runner spent waiting on a quota or retry pause."""
    working = getattr(sample, "working_time", None)
    if not working:
        return None
    waited = ((sample.output.metadata or {}).get("waited_s") or 0) if sample.output else 0
    return round(max(working - waited, 0.0), 1)

