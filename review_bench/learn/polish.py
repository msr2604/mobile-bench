"""Optional: let a model rewrite proposed lessons in clearer words. Needs inspect-ai and a model.

The rewrite must pass the same generic-wording lint; if it does not, the template
wording stays. Accepted and rejected lessons are never rewritten.
"""

from __future__ import annotations

import asyncio
import json

from review_bench.core import lessonfile
from review_bench.core.paths import local_lessons_dir
from review_bench.learn.lessons import lint

PROMPT = """Rewrite this lesson for a public benchmark of AI code review on mobile apps (Android, iOS, Flutter, React Native).
Keep the meaning and the facts. Make it short, plain and useful to anyone running or extending the benchmark.
Never mention task ids, file paths, line numbers, repositories, links or model names.
Reply with JSON only: {{"title": "...", "lesson": "...", "why": "...", "how_to_apply": "..."}}

Current lesson:
{lesson}"""


async def _rewrite(model_name: str, lesson: lessonfile.Lesson) -> dict | None:
    from inspect_ai.model import get_model

    model = get_model(model_name)
    body = {k: getattr(lesson, k) for k in ("title", "lesson", "why", "how_to_apply")}
    out = await model.generate(PROMPT.format(lesson=json.dumps(body, indent=2)))
    text = out.completion
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < 0:
        return None
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
    return data if all(isinstance(data.get(k), str) and data[k].strip() for k in body) else None


def polish(model_name: str, task_ids: set[str] = frozenset(), root=None) -> dict:
    summary = {"rewritten": [], "kept": []}
    root = root or local_lessons_dir()
    for lesson in lessonfile.load_all(root, "proposed"):
        data = asyncio.run(_rewrite(model_name, lesson))
        if not data:
            summary["kept"].append(lesson.id)
            continue
        candidate = lessonfile.Lesson(**{**lesson.__dict__, **data})
        if lint(candidate, task_ids):
            summary["kept"].append(lesson.id)
            continue
        lessonfile.save(candidate, root)
        summary["rewritten"].append(lesson.id)
    return summary
