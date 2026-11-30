"""Save one adoption snapshot. Each source is optional; a failed source is recorded as an error, never guessed."""

from __future__ import annotations

import json
import os
import shutil
import ssl
import subprocess
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

from review_bench.maintainer import home

DEFAULT_CONFIG = {
    "github_repo": "msr2604/mobile-review-bench",
    "pypi_package": None,
    "hf_dataset": None,
    "arxiv_ids": [],
}


def load_config(root: Path | None = None) -> dict:
    root = root or home()
    path = root / "config.json"
    if not path.exists():
        root.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(DEFAULT_CONFIG, indent=2) + "\n", encoding="utf-8")
    return {**DEFAULT_CONFIG, **json.loads(path.read_text(encoding="utf-8"))}


def _gh_bin() -> str | None:
    return os.environ.get("GH_BIN") or shutil.which("gh")


def _gh(path: str) -> dict | list:
    gh = _gh_bin()
    if not gh:
        raise RuntimeError("gh CLI not found (set GH_BIN)")
    out = subprocess.run([gh, "api", path], capture_output=True, text=True, timeout=60)
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip()[:300])
    return json.loads(out.stdout)


def _ssl_context() -> ssl.SSLContext:
    try:
        import certifi  # optional; some Python installs ship without CA certificates

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def _http_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "review-bench-maintainer"})
    with urllib.request.urlopen(req, timeout=30, context=_ssl_context()) as resp:
        return json.loads(resp.read().decode("utf-8"))


def github(repo: str) -> dict:
    info = _gh(f"repos/{repo}")
    data = {
        "stars": info.get("stargazers_count"),
        "forks": info.get("forks_count"),
        "watchers": info.get("subscribers_count"),
        "open_issues": info.get("open_issues_count"),
        "private": info.get("private"),
    }
    for kind in ("views", "clones"):
        t = _gh(f"repos/{repo}/traffic/{kind}")
        data[kind] = {"count": t.get("count"), "uniques": t.get("uniques"), "daily": t.get(kind, [])}
    data["referrers"] = _gh(f"repos/{repo}/traffic/popular/referrers")
    data["paths"] = _gh(f"repos/{repo}/traffic/popular/paths")
    prs = _gh(f"repos/{repo}/pulls?state=all&per_page=100")
    owner = repo.split("/")[0].lower()
    data["outside_prs"] = sum(1 for p in prs if (p.get("user") or {}).get("login", "").lower() != owner)
    issues = _gh(f"repos/{repo}/issues?state=all&per_page=100")
    data["outside_issues"] = sum(
        1 for i in issues if "pull_request" not in i and (i.get("user") or {}).get("login", "").lower() != owner
    )
    return data


def pypi(package: str) -> dict:
    return _http_json(f"https://pypistats.org/api/packages/{package}/recent").get("data", {})


def huggingface(dataset: str) -> dict:
    info = _http_json(f"https://huggingface.co/api/datasets/{dataset}")
    return {"downloads_last_month": info.get("downloads"), "likes": info.get("likes")}


def citations(arxiv_ids: list[str]) -> dict:
    out = {}
    for aid in arxiv_ids:
        info = _http_json(f"https://api.semanticscholar.org/graph/v1/paper/arXiv:{aid}?fields=title,citationCount")
        out[aid] = {"title": info.get("title"), "citations": info.get("citationCount")}
    return out


def collect(root: Path | None = None) -> Path:
    root = root or home()
    cfg = load_config(root)
    snap: dict = {"taken": datetime.now(timezone.utc).isoformat(timespec="seconds"), "sources": {}, "errors": {}}
    jobs = [
        ("github", cfg.get("github_repo"), github),
        ("pypi", cfg.get("pypi_package"), pypi),
        ("huggingface", cfg.get("hf_dataset"), huggingface),
        ("citations", cfg.get("arxiv_ids") or None, citations),
    ]
    for name, arg, fn in jobs:
        if not arg:
            continue
        try:
            snap["sources"][name] = fn(arg)
        except Exception as exc:  # noqa: BLE001 - record and move on, never invent a value
            snap["errors"][name] = str(exc)[:300]
    gh = snap["sources"].get("github", {})
    snap["summary"] = {
        k: v for k, v in {
            "stars": gh.get("stars"),
            "forks": gh.get("forks"),
            "views_14d": (gh.get("views") or {}).get("count"),
            "clones_14d": (gh.get("clones") or {}).get("count"),
            "outside_prs": gh.get("outside_prs"),
            "outside_issues": gh.get("outside_issues"),
            "pypi_last_month": (snap["sources"].get("pypi") or {}).get("last_month"),
            "hf_downloads_last_month": (snap["sources"].get("huggingface") or {}).get("downloads_last_month"),
            "citations": sum((c.get("citations") or 0) for c in (snap["sources"].get("citations") or {}).values()) or None,
        }.items() if v is not None
    }
    folder = root / "snapshots"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{date.today().isoformat()}.json"
    path.write_text(json.dumps(snap, indent=2) + "\n", encoding="utf-8")
    return path
