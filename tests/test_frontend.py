import ast
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
CONTRACT = open(os.path.join(ROOT, "contract.py"), encoding="utf-8").read()


def methods():
    tree = ast.parse(CONTRACT)
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "PostPact")
    return {n.name for n in cls.body if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")}


def params(name):
    sig = re.search(r"def %s\((.*?)\) -> str" % name, CONTRACT, re.S).group(1)
    return [p.strip().split(":")[0].split("=")[0].strip() for p in sig.split(",") if p.strip() and p.strip() != "self"]


def script():
    return re.search(r'<script type="module">(.*?)</script>', HTML, re.S).group(1)


class TestFrontend(unittest.TestCase):
    def test_single_file_with_genlayer_js(self):
        self.assertIn('from "https://esm.sh/genlayer-js@latest"', HTML)
        self.assertIn('from "https://esm.sh/genlayer-js@latest/chains"', HTML)
        self.assertEqual(len(re.findall(r'<script type="module">', HTML)), 1)
        for inline in re.findall(r"<script>(.*?)</script>", HTML, re.S):
            self.assertLess(len(inline), 300)
            self.assertIn("postpact.theme", inline)

    def test_every_called_method_exists(self):
        s = script()
        called = set(re.findall(r'(?:read|readJson)\("([a-z_]+)"', s))
        called |= set(re.findall(r'write\([^,]+,\s*"[^"]*",\s*"([a-z_]+)"', s))
        self.assertGreaterEqual(len(called), 14)
        self.assertEqual(called - methods(), set())

    def test_every_write_method_is_reachable(self):
        used = set(re.findall(r'"([a-z_]+)"', script()))
        for name in ("create_deal", "accept_deal", "submit_post", "verify", "appeal", "cancel_deal", "finalize", "withdraw"):
            self.assertIn(name, used)

    def test_required_views_are_used(self):
        for name in ("get_config", "get_stats", "get_accounting", "list_deals", "get_deal", "get_activity",
                     "get_party_deals", "get_balance"):
            self.assertIn('"%s"' % name, script())

    def test_argument_order_matches_contract(self):
        self.assertEqual(params("create_deal"), ["title", "creator", "mentions", "hashtags", "disclosure", "min_days", "deadline_days"])
        self.assertIn('"create_deal", [t, cr, ms.join(", "), ts.join(", "), dsc, f.hold, f.due]', script())
        self.assertEqual(params("accept_deal"), ["deal_id"])
        self.assertEqual(params("submit_post"), ["deal_id", "post_url"])
        self.assertEqual(params("appeal"), ["deal_id", "reason"])
        self.assertIn('"appeal", [d.id, r], bond', script())

    def test_fields_read_from_json_exist_in_contract(self):
        for field in ("held_in_escrow", "flows_balance", "balance_covers_liabilities", "pass_rate_bps", "paid_creators_wei",
                      "volume_wei", "verify_opens_epoch", "appeal_ends_epoch", "settled_epoch", "updated_epoch",
                      "payout_bps", "page_state", "day_seconds", "bond_bps", "appeal_bond_bps", "refunded_wei",
                      "max_verify_attempts", "inconclusive_timeout_seconds", "retry_seconds", "last_check_epoch",
                      "deadline_epoch", "post_url", "items_total", "by_outcome"):
            self.assertIn(field, CONTRACT, field)
            self.assertIn(field, script(), field)

    def test_every_event_kind_has_a_feed_entry(self):
        kinds = set(re.findall(r'self\._log\("([a-z]+)"', CONTRACT)) | {"settled", "expired", "missed"}
        ui = set(re.findall(r"^  ([a-z]+): \[\"", script(), re.M))
        self.assertEqual(kinds - ui, set())

    def test_contract_data_is_never_inserted_as_html(self):
        for forbidden in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
            self.assertNotIn(forbidden, script())

    def test_private_key_is_not_persisted(self):
        self.assertNotRegex(script(), r"localStorage\.setItem\([^)]*(pk|key)")

    def test_standard_requirements(self):
        self.assertIn("text-size-adjust:100%", HTML)
        self.assertNotIn("tabular-nums", HTML)
        self.assertIn("prefers-color-scheme: dark", HTML)
        self.assertIn("Public+Sans", HTML)
        self.assertIn('class="skip"', HTML)
        self.assertIn("prefers-reduced-motion", HTML)
        self.assertNotIn("gradient(", HTML)
        self.assertNotRegex(HTML, r"box-shadow:0 0 \d+px")
        self.assertNotRegex(HTML, r'type="date"')

    def test_wallet_and_contract_address_paths(self):
        s = script()
        for needle in ("DEFAULT_CONTRACT_ADDRESS", 'get("contract")', "Test session", "Browser wallet", "private key",
                       "wallet_switchEthereumChain", "sim_fundAccount", "ACCEPTED", "FINALIZED"):
            self.assertIn(needle, s if needle != "private key" else s.replace("Studio private key", "private key"))

    def test_tab_bar_and_routes(self):
        for tab in ('["create", "plus"', '["deals", "list"', '["account", "user"', '["lab", "flask"'):
            self.assertIn(tab, script())
        self.assertIn("#/deal/", HTML)
        self.assertIn('addEventListener("hashchange", route)', HTML)
        self.assertIn("grid-template-columns:repeat(4", HTML)
        self.assertIn("min-width:1024px", HTML)


if __name__ == "__main__":
    unittest.main()
