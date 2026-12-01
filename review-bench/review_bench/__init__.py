"""Mobile Review Bench: can an AI spot what is wrong in a mobile pull request?

Modules (see docs/architecture.md):
    core        shared contracts: taxonomy, packs, tasks, scoring, prompt, run cards, lesson files
    runner      runs the bench with Inspect AI and writes run cards
    mine        finds candidate fix commits and builds new tasks
    label       checks answer keys (AI check) and judges alarms on clean tasks
    learn       turns run cards into generic lessons
    report      turns a run card into a readable summary with next steps
    product     finds pain points and opportunities, drafts the next-version plan
    community   share bundles, weekly intake, cross-user rules, leaderboard
    flows       the only orchestration layer: setup, the after-run loop, lesson trials
"""

from review_bench.core import __version__

__all__ = ["__version__"]
