"""The published bench 0.8 run cards: safe to share, and the same numbers as the leaderboard's submissions."""

import json
import re
import unittest

from review_bench.core import runcard
from review_bench.core.paths import ROOT

CARDS = ROOT / "docs" / "data" / "bench-0.8"
SUBMISSIONS = ROOT / "leaderboard" / "submissions"


class PublishedCards(unittest.TestCase):
    def setUp(self):
        self.cards = runcard.load_cards(CARDS)

    def test_one_card_per_model_and_diff_size(self):
        runs = {(c["model"], c["selection"]["context"]) for c in self.cards}
        self.assertEqual((len(self.cards), len(runs), len({m for m, _ in runs})), (12, 12, 6))

    def test_nothing_local_is_published(self):
        for path in CARDS.glob("*.json"):
            text = path.read_text(encoding="utf-8")
            with self.subTest(path.name):
                self.assertNotIn("log_file", json.loads(text))
                self.assertIsNone(re.search(r"/(Users|home|private|var|tmp)/|[A-Z]:\\\\|\.eval\b", text))

    def test_totals_follow_from_the_attempts_and_match_the_submission(self):
        for card in self.cards:
            with self.subTest(card["run_id"]):
                self.assertEqual(runcard.build_card(card, card["results"])["totals"], card["totals"])
                shared = json.loads((SUBMISSIONS / f"{card['run_id']}.json").read_text(encoding="utf-8"))
                self.assertEqual(shared["totals"], card["totals"])


if __name__ == "__main__":
    unittest.main()
