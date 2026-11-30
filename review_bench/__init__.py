"""Mobile Review Bench: can an AI spot what is wrong in a mobile pull request?

Modules (see docs/architecture.md):
    core        shared contracts: taxonomy, packs, tasks, scoring, prompt, run cards, lesson files
    runner      runs the bench with Inspect AI and writes run cards
    mine        finds candidate fix commits and builds new tasks
    label       checks answer keys against the evidence (AI check)
    learn       turns run cards into generic lessons
    product     finds pain points and opportunities, drafts the next-version plan
    maintainer  adoption snapshots and impact report for the project owner
    usage       opt-in anonymous usage pings
"""

from review_bench.core import __version__

__all__ = ["__version__"]
