import json
import unittest

from tests._bootstrap import *


class TestCreate(unittest.TestCase):
    def setUp(self):
        self.c = make()

    def test_create_stores_brief_and_holds_payment(self):
        out = create(self.c, gen=25)
        d = deal(self.c, out["deal_id"])
        self.assertEqual(d["status"], "OPEN")
        self.assertEqual(d["brief"]["mentions"], ["@northbrew"])
        self.assertEqual(d["brief"]["hashtags"], ["#northbrew", "#coffee"])
        self.assertEqual(d["brief"]["disclosure"], "#ad")
        self.assertEqual(int(d["payment"]), 25 * GEN)
        self.assertEqual(int(d["bond"]), 3 * GEN)
        self.assertEqual(int(d["appeal_bond"]), 3 * GEN)
        self.assertEqual(d["items_total"], 5)
        self.assertEqual(d["deadline_epoch"], d["created_epoch"] + 7 * PostPact.DAY_SECONDS)
        invariants(self, self.c)

    def test_minimum_bond_is_one_gen(self):
        d = deal(self.c, create(self.c, gen=3)["deal_id"])
        self.assertEqual(int(d["bond"]), GEN)

    def test_hashtags_are_normalized_and_deduplicated(self):
        d = deal(self.c, create(self.c, hashtags="coffee, #Coffee\n#latte")["deal_id"])
        self.assertEqual(d["brief"]["hashtags"], ["#coffee", "#latte"])

    def test_bad_inputs_bounce_the_payment(self):
        cases = [
            dict(title=""), dict(creator="nope"), dict(hashtags="#bad tag"), dict(disclosure="x"),
            dict(min_days=0), dict(min_days=31), dict(deadline_days=0), dict(deadline_days=61),
            dict(mentions=",".join(f"@m{i}" for i in range(6))), dict(creator=BRAND),
        ]
        for case in cases:
            with self.subTest(case=case):
                with self.assertRaises(Bounced) as ctx:
                    create(self.c, **case)
                self.assertEqual(ctx.exception.refunded, 10 * GEN)
        self.assertEqual(balance(self.c, BRAND), len(cases) * 10 * GEN)
        self.assertEqual(json.loads(self.c.get_stats())["deals"], 0)
        invariants(self, self.c)

    def test_fractional_payment_bounces(self):
        set_caller(BRAND)
        with self.assertRaises(Bounced):
            pay(self.c, "create_deal", GEN + 1, "t", "", "", "#a", "#ad", 1, 1)
        invariants(self, self.c)

    def test_zero_payment_is_refused(self):
        set_caller(BRAND)
        msg = user_error(self, self.c.create_deal, "t", "", "", "#a", "#ad", 1, 1)
        self.assertIn("whole number of GEN", msg)


class TestAcceptSubmit(unittest.TestCase):
    def setUp(self):
        self.c = make()
        self.id = create(self.c)["deal_id"]

    def test_accept_takes_bond_and_credits_excess(self):
        accept(self.c, self.id, value=3 * GEN)
        d = deal(self.c, self.id)
        self.assertEqual(d["status"], "ACCEPTED")
        self.assertEqual(d["creator"], CREATOR)
        self.assertEqual(balance(self.c, CREATOR), 2 * GEN)
        invariants(self, self.c)

    def test_brand_cannot_accept_and_short_bond_bounces(self):
        with self.assertRaises(Bounced):
            accept(self.c, self.id, who=BRAND)
        with self.assertRaises(Bounced):
            accept(self.c, self.id, value=0 + GEN // 2)
        invariants(self, self.c)

    def test_invited_deal_is_reserved(self):
        rid = create(self.c, creator=CREATOR_2)["deal_id"]
        with self.assertRaises(Bounced) as ctx:
            accept(self.c, rid, who=CREATOR)
        self.assertIn("invited", ctx.exception.reason)
        accept(self.c, rid, who=CREATOR_2)
        self.assertEqual(deal(self.c, rid)["creator"], CREATOR_2)
        self.assertEqual(json.loads(self.c.get_party_deals(CREATOR_2))["total"], 1)

    def test_accept_after_deadline_bounces(self):
        CLOCK.advance(7 * PostPact.DAY_SECONDS)
        with self.assertRaises(Bounced):
            accept(self.c, self.id)

    def test_submit_rules(self):
        accept(self.c, self.id)
        set_caller(STRANGER)
        user_error(self, self.c.submit_post, self.id, POST_URL)
        set_caller(CREATOR)
        for bad in ("http://example.com/p", "https://", "ftp://x.com", "https://exa mple.com/p", "https://x.com/" + "a" * 300):
            with self.subTest(bad=bad):
                user_error(self, self.c.submit_post, self.id, bad)
        out = submit(self.c, self.id)
        d = deal(self.c, self.id)
        self.assertEqual(d["status"], "SUBMITTED")
        self.assertEqual(out["verify_opens_epoch"], d["submitted_epoch"] + 3 * PostPact.DAY_SECONDS)
        user_error(self, self.c.submit_post, self.id, POST_URL)

    def test_cancel_only_open_by_brand(self):
        set_caller(STRANGER)
        user_error(self, self.c.cancel_deal, self.id)
        set_caller(BRAND)
        self.c.cancel_deal(self.id)
        self.assertEqual(deal(self.c, self.id)["status"], "CANCELLED")
        self.assertEqual(balance(self.c, BRAND), 10 * GEN)
        user_error(self, self.c.cancel_deal, self.id)
        invariants(self, self.c)


if __name__ == "__main__":
    unittest.main()
