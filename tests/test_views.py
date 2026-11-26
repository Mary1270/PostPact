import json
import unittest

from tests._bootstrap import *


class TestViews(unittest.TestCase):
    def setUp(self):
        self.c = make()
        self.a = create(self.c, gen=10, title="First")["deal_id"]
        self.b = live_deal(self.c, gen=5, title="Second")
        verify(self.c, self.b, Web(page()))

    def test_config_exposes_rules(self):
        cfg = json.loads(self.c.get_config())
        for key in ("mode", "day_seconds", "appeal_window_seconds", "retry_seconds", "inconclusive_timeout_seconds",
                    "max_verify_attempts", "bond_bps", "appeal_bond_bps", "min_payment_gen", "max_payment_gen",
                    "min_hold_days", "max_hold_days", "min_deadline_days", "max_deadline_days", "max_mentions",
                    "max_hashtags", "critical_kinds"):
            self.assertIn(key, cfg)

    def test_stats_count_every_status(self):
        s = json.loads(self.c.get_stats())
        self.assertEqual(s["deals"], 2)
        self.assertEqual(s["live"], 2)
        self.assertEqual(s["by_status"]["OPEN"], 1)
        self.assertEqual(s["by_status"]["CHECKED"], 1)
        self.assertEqual(s["verifications"], 1)
        self.assertEqual(int(s["volume_wei"]), 15 * GEN)
        self.assertEqual(int(s["held_wei"]), 16 * GEN)

    def test_list_is_newest_first_with_timestamps(self):
        out = json.loads(self.c.list_deals(0, 10))
        self.assertEqual(out["total"], 2)
        self.assertEqual([d["id"] for d in out["items"]], [self.b, self.a])
        for d in out["items"]:
            for key in ("created_epoch", "updated_epoch", "deadline_epoch", "status", "payment", "items_total"):
                self.assertIn(key, d)
        self.assertEqual(len(json.loads(self.c.list_deals(1, 10))["items"]), 1)

    def test_party_deals(self):
        self.assertEqual(json.loads(self.c.get_party_deals(BRAND))["total"], 2)
        self.assertEqual(json.loads(self.c.get_party_deals(CREATOR.upper().replace("0X", "0x")))["total"], 1)
        self.assertEqual(json.loads(self.c.get_party_deals(STRANGER))["total"], 0)

    def test_activity_feed(self):
        out = json.loads(self.c.get_activity(0, 50))
        kinds = [e["kind"] for e in out["items"]]
        self.assertEqual(kinds, ["verified", "submitted", "accepted", "created", "created"])
        for e in out["items"]:
            self.assertIn("epoch", e)
            self.assertIn("deal_id", e)

    def test_preview_terms(self):
        self.assertEqual(json.loads(self.c.preview_terms(25)), {"appeal_bond_gen": 3, "bond_gen": 3, "payment_gen": 25})
        user_error(self, self.c.preview_terms, 0)

    def test_get_deal_unknown(self):
        user_error(self, self.c.get_deal, 99)

    def test_accounting_balanced(self):
        acct = invariants(self, self.c)
        self.assertEqual(int(acct["held_in_escrow"]), 16 * GEN)


if __name__ == "__main__":
    unittest.main()
