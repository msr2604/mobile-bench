"""Static SVG figures for the README, built from run cards. Light and dark variants.

    review-bench figures --out docs/images

Colours follow a validated reference palette: one blue series for the scatter, a single-hue blue
ramp for the heatmap, neutral inks for text. Every figure is backed by the results table in the README.
"""

from __future__ import annotations

from html import escape
from textwrap import wrap

from review_bench.core.diffs import new_file_lines
from review_bench.core.scoring import same_path

THEMES = {
    "light": {"surface": "#fcfcfb", "ink": "#0b0b0b", "ink2": "#52514e", "muted": "#898781", "grid": "#e1e0d9",
              "axis": "#c3c2b7", "series": "#2a78d6", "tint": "#cde2fb", "code_bg": "#f3f3f0"},
    "dark": {"surface": "#1a1a19", "ink": "#f0efec", "ink2": "#c3c2b7", "muted": "#898781", "grid": "#2c2c2a",
             "axis": "#383835", "series": "#3987e5", "tint": "#184f95", "code_bg": "#232322"},
}
# Single-hue blue ramp, light -> dark (low -> high in light mode; reversed for dark mode).
RAMP = ["#cde2fb", "#b7d3f6", "#9ec5f4", "#86b6ef", "#6da7ec", "#5598e7", "#3987e5", "#2a78d6", "#256abf",
        "#1c5cab", "#184f95", "#104281", "#0d366b"]
FONT = 'font-family="system-ui, -apple-system, Segoe UI, sans-serif"'
MONO = 'font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"'
# Published results run every model at its High setting, so names leave the setting out; default-effort runs say so.
NAMES = {"claudecode/sonnet-high": "Claude Sonnet 5.5", "claudecode/opus-high": "Claude Opus 5.5",
         "claudecode/fable-high": "Claude Fable 5.2", "claudecode/haiku-high": "Claude Haiku 5.5",
         "antigravity/gemini-4-neon-high": "Gemini 4 Neon", "antigravity/gemini-4-hydrogen-high": "Gemini 4 Hydrogen",
         "claudecode/sonnet": "Claude Sonnet 5.5 (default effort)", "claudecode/opus": "Claude Opus 5.5 (default effort)",
         "claudecode/fable": "Claude Fable 5.2 (default effort)", "claudecode/haiku": "Claude Haiku 5.5 (default effort)"}


def _name(model: str) -> str:
    return NAMES.get(model, model)


def _svg(width: int, height: int, theme: dict, body: list[str], label: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
            f'role="img" aria-label="{escape(label)}" {FONT}>\n'
            f'<rect width="{width}" height="{height}" rx="8" fill="{theme["surface"]}"/>\n' + "\n".join(body) + "\n</svg>\n")


def _text(x, y, s, fill, size=13, anchor="start", weight=400, extra="") -> str:
    return (f'<text x="{x:.1f}" y="{y:.1f}" fill="{fill}" font-size="{size}" text-anchor="{anchor}" '
            f'font-weight="{weight}" {extra}>{escape(str(s))}</text>')


def tradeoff(cards: list[dict], mode: str = "light") -> str:
    """Scatter: x = correct approvals, y = bugs found. One dot per model, its name right beside it (numbers are in the table)."""
    t = THEMES[mode]
    w, h, left, right, top, bottom = 900, 440, 70, 230, 78, 58  # right margin leaves room for labels
    pw, ph = w - left - right, h - top - bottom
    y_lo = 0.5

    def px(v):
        return left + v * pw

    def py(v):
        return top + (1 - (v - y_lo) / (1 - y_lo)) * ph

    body = [_text(24, 32, "Bugs found vs correct approvals", t["ink"], 18, weight=600),
            _text(24, 54, "Each dot is a model. Up = finds more real bugs. Right = fewer false alarms on clean PRs.", t["ink2"], 13)]
    for i in range(6):  # x grid 0..100
        v = i / 5
        body.append(f'<line x1="{px(v):.1f}" y1="{top}" x2="{px(v):.1f}" y2="{top + ph}" stroke="{t["grid"]}" stroke-width="1"/>')
        body.append(_text(px(v), top + ph + 20, f"{v:.0%}", t["muted"], 12, "middle"))
    for i in range(6):  # y grid 50..100
        v = y_lo + i * 0.1
        body.append(f'<line x1="{left}" y1="{py(v):.1f}" x2="{left + pw}" y2="{py(v):.1f}" stroke="{t["grid"]}" stroke-width="1"/>')
        body.append(_text(left - 10, py(v) + 4, f"{v:.0%}", t["muted"], 12, "end"))
    body.append(f'<line x1="{left}" y1="{top + ph}" x2="{left + pw}" y2="{top + ph}" stroke="{t["axis"]}" stroke-width="1"/>')
    body.append(_text(left + pw / 2, h - 14, "Correct approvals", t["ink2"], 13, "middle"))
    body.append(_text(18, top + ph / 2, "Bugs found", t["ink2"], 13, "middle", extra=f'transform="rotate(-90 18 {top + ph / 2:.1f})"'))
    body.append(_text(left + pw - 6, top + ph - 10, "better ↗ (up and right)", t["muted"], 12, "end"))

    points = [(c["totals"]["clean_pass_rate"], c["totals"]["recall"], _name(c["model"])) for c in cards
              if c["totals"].get("clean_pass_rate") is not None and c["totals"].get("recall") is not None]
    placed: list[tuple[float, float, float, float]] = [(px(x) - 8, py(y) - 8, px(x) + 8, py(y) + 8) for x, y, _ in points]  # labels avoid dots
    for x, y, name in sorted(points, key=lambda p: (-p[1], p[0])):
        cx, cy = px(x), py(y)
        label = name
        lw = 7.0 * len(label)
        options = [(cx + 10, cy + 4, "start"), (cx - 10, cy + 4, "end"), (cx - lw / 2, cy - 13, "start"), (cx - lw / 2, cy + 21, "start"),
                   (cx + 6, cy - 10, "start"), (cx + 6, cy + 18, "start"), (cx - 6, cy - 10, "end"), (cx - 6, cy + 18, "end")]

        def box(o, lw=lw):
            x0 = o[0] if o[2] == "start" else o[0] - lw
            return (x0, o[1] - 12, x0 + lw, o[1] + 4)

        def clash(b):
            outside = b[0] < left or b[2] > w - 12 or b[1] < top or b[3] > top + ph
            return outside or any(not (b[2] < p[0] or b[0] > p[2] or b[3] < p[1] or b[1] > p[3]) for p in placed)

        def overlap(b):  # fallback when every spot clashes: the one covering the least of other labels and dots
            return sum(max(0, min(b[2], q[2]) - max(b[0], q[0])) * max(0, min(b[3], q[3]) - max(b[1], q[1])) for q in placed)

        lx, ly, anchor = next((o for o in options if not clash(box(o))), min(options, key=lambda o: overlap(box(o))))
        placed.append(box((lx, ly, anchor)))
        body.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="6" fill="{t["series"]}" stroke="{t["surface"]}" stroke-width="2"/>')
        body.append(_text(lx, ly, label, t["ink"], 13, anchor))
    return _svg(w, h, t, body, "Scatter of bugs found against correct approvals, one dot per model")


def bucket_heatmap(cards: list[dict], mode: str = "light") -> str:
    """Rows = models, columns = buckets with defects; cell = share of defects found."""
    t = THEMES[mode]
    buckets = sorted({b for c in cards for b in c.get("per_bucket", {})})
    repeats = max(c.get("repeats", 1) for c in cards)
    counts = {b: max(c["per_bucket"].get(b, {}).get("defects", 0) // max(c.get("repeats", 1), 1) for c in cards) for b in buckets}
    rows = sorted(cards, key=lambda c: -(c["totals"]["recall"] or 0))
    left, top, cw, ch = 170, 104, 104, 40
    w, h = left + cw * len(buckets) + 30, top + ch * len(rows) + 56
    lo = 0.5
    body = [_text(24, 32, "Bugs found, by kind of bug", t["ink"], 18, weight=600),
            _text(24, 54, "Share of labelled bugs each model found. " + ("Darker" if mode == "light" else "Lighter") + " = more found.",
                  t["ink2"], 13)]
    for j, b in enumerate(buckets):
        x = left + j * cw + cw / 2
        words = b.replace("_", " ").split()
        lines = [" ".join(words[: (len(words) + 1) // 2]), " ".join(words[(len(words) + 1) // 2:])] if len(words) > 1 else [words[0], ""]
        body.append(_text(x, top - 32, lines[0], t["ink2"], 12, "middle"))
        if lines[1]:
            body.append(_text(x, top - 18, lines[1], t["ink2"], 12, "middle"))
        body.append(_text(x, top - 4, f"n={counts[b]}", t["muted"], 11, "middle"))
    ramp = RAMP if mode == "light" else list(reversed(RAMP))[:-2]
    for i, c in enumerate(rows):
        y = top + i * ch
        body.append(_text(left - 12, y + ch / 2 + 4, _name(c["model"]), t["ink"], 13, "end"))
        for j, b in enumerate(buckets):
            v = c["per_bucket"].get(b, {}).get("recall")
            x = left + j * cw
            if v is None:
                body.append(_text(x + cw / 2, y + ch / 2 + 4, "–", t["muted"], 12, "middle"))
                continue
            step = round(max(0.0, (v - lo) / (1 - lo)) * (len(ramp) - 1))
            fill = ramp[step]
            dark_cell = (step >= 7) if mode == "light" else (step <= 5)
            ink = "#ffffff" if dark_cell else "#0b0b0b"
            body.append(f'<rect x="{x + 1:.1f}" y="{y + 1:.1f}" width="{cw - 2}" height="{ch - 2}" rx="4" fill="{fill}"/>')
            body.append(_text(x + cw / 2, y + ch / 2 + 5, f"{v:.0%}", ink, 13, "middle", 600))
    body.append(_text(24, h - 16, f"Colour scale starts at 50%. n = labelled bugs in the test split; each was attempted {repeats} times.",
                      t["muted"], 11))
    return _svg(w, h, t, body, "Heatmap of the share of defects found per model and bucket")


def example_catch(task: dict, finding: dict, meta: dict, mode: str = "light", context: int = 3) -> str:
    """A real task: the diff lines around the reviewer's finding, and what the reviewer said."""
    t = THEMES[mode]
    lines = new_file_lines(task["input"]["diff"])
    target_file = next(f for f, _ in lines if same_path(f, finding["file"]))
    n0 = int(finding["line"])
    shown = [(n, lines[(target_file, n)]) for n in range(n0 - context, n0 + context + 1) if (target_file, n) in lines]
    w, lh = 900, 22
    why = wrap(finding["why"], 104)
    h = 136 + lh * len(shown) + 26 + 20 * len(why) + 44
    body = [_text(24, 32, meta["title"], t["ink"], 18, weight=600),
            _text(24, 54, meta["subtitle"], t["ink2"], 13),
            _text(24, 86, target_file, t["muted"], 12, extra=MONO)]
    y = 100
    body.append(f'<rect x="20" y="{y}" width="{w - 40}" height="{lh * len(shown) + 12}" rx="6" fill="{t["code_bg"]}"/>')
    y += 6
    for n, code in shown:
        if n == n0:
            body.append(f'<rect x="20" y="{y}" width="{w - 40}" height="{lh}" fill="{t["tint"]}"/>')
            body.append(f'<rect x="20" y="{y}" width="4" height="{lh}" fill="{t["series"]}"/>')
        body.append(_text(66, y + 15, n, t["muted"], 12, "end", extra=MONO))
        snippet = code if len(code) < 110 else code[:107] + "..."
        body.append(_text(80, y + 15, snippet, t["ink"], 12.5, extra=f'{MONO} xml:space="preserve"'))
        y += lh
    y += 32
    body.append(_text(24, y, f"{meta['reviewer']} flagged line {n0} ({finding['severity']}):", t["ink"], 13, weight=600))
    y += 6
    for line in why:
        y += 20
        body.append(_text(24, y, line, t["ink2"], 13))
    body.append(_text(24, h - 16, meta["footer"], t["muted"], 11))
    return _svg(w, h, t, body, f"Example: {meta['title']}")
