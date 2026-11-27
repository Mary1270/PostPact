"""Shared test helpers: load the contract against the SDK stub, control the
clock, attach GEN to calls, fake the post page and the model, and check the
accounting invariants after every scenario."""
import datetime as _dt
import importlib.util
import json
import os
import re
import sys
from unittest.mock import patch

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(_HERE, "genlayer_stub"))

ROOT = os.path.dirname(_HERE)
CONTRACT_PATH = os.environ.get("PP_CONTRACT") or os.path.join(ROOT, "contract.py")
_spec = importlib.util.spec_from_file_location("postpact_contract", CONTRACT_PATH)
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)

PostPact = m.PostPact
gl = m.gl
Address = m.Address
u256 = m.u256
GEN = 10 ** 18
UTC = _dt.timezone.utc
BASE = _dt.datetime(2026, 11, 1, 9, 0, 0, tzinfo=UTC)

BRAND = "0x" + "b1" * 20
BRAND_2 = "0x" + "b2" * 20
CREATOR = "0x" + "c1" * 20
CREATOR_2 = "0x" + "c2" * 20
KEEPER = "0x" + "e1" * 20
STRANGER = "0x" + "d1" * 20

POST_URL = "https://raw.githubusercontent.com/Mary1270/PostPact/main/demo/post-pass.md"


class Clock:
    def __init__(self):
        self.now = BASE

    def reset(self):
        self.now = BASE

    def advance(self, seconds):
        self.now = self.now + _dt.timedelta(seconds=int(seconds))

    def to(self, epoch):
        self.now = _dt.datetime.fromtimestamp(int(epoch), UTC)


CLOCK = Clock()
PostPact._now_utc = staticmethod(lambda: CLOCK.now)
_FLOW = {"in": 0}


def set_caller(address):
    gl.message.sender_address = Address(address)


def make():
    CLOCK.reset()
    gl.evm.transfers.clear()
    _FLOW["in"] = 0
    set_caller(BRAND)
    return PostPact()


class Bounced(Exception):
    def __init__(self, reason, refunded):
        super().__init__(reason)
        self.reason = reason
        self.refunded = refunded


def pay(c, method, value, *args):
    gl.message.value = u256(value)
    c.balance = u256(int(c.balance) + value)
    _FLOW["in"] += value
    try:
        out = getattr(c, method)(*args)
    except Exception:
        c.balance = u256(int(c.balance) - value)
        _FLOW["in"] -= value
        raise
    finally:
        gl.message.value = u256(0)
    data = json.loads(out)
    if isinstance(data, dict) and "rejected" in data:
        raise Bounced(data["rejected"], int(data["refunded_wei"]))
    return data


def sync_balance(c):
    out = sum(t["value"] for t in gl.evm.transfers)
    c.balance = u256(_FLOW["in"] - out)


def invariants(tc, c):
    sync_balance(c)
    acct = json.loads(c.get_accounting())
    tc.assertTrue(acct["balance_covers_liabilities"], acct)
    tc.assertTrue(acct["flows_balance"], acct)
    tc.assertEqual(int(acct["contract_balance"]), int(acct["liabilities"]), acct)
    held = 0
    for raw in c.deals.values():
        d = json.loads(raw)
        if d["status"] in m.LIVE_STATUSES:
            held += int(d["payment"]) + (int(d["bond"]) if d["creator"] else 0)
    tc.assertEqual(held, int(c.held_total))
    tc.assertEqual(sum(int(v) for v in c.pending_withdrawals.values()), int(c.owed_total))
    stats = json.loads(c.get_stats())
    tc.assertEqual(sum(stats["by_status"].values()), stats["deals"])
    return acct


def page(mentions=("@northbrew",), hashtags=("#northbrew", "#coffee"), disclosure="#ad", extra=""):
    body = ["Morning ritual with my new favourite beans."]
    body += list(mentions) + list(hashtags)
    if disclosure:
        body.append(disclosure)
    body.append(extra)
    return " ".join(b for b in body if b)


class Web:
    def __init__(self, text=None, error=None):
        self.text = text if text is not None else page()
        self.error = error
        self.calls = []

    def render(self, url, mode="text"):
        self.calls.append(url)
        if self.error:
            raise self.error
        return self.text


class Model:
    """Answers the checklist prompt. `results` maps item ids to a result;
    unlisted ids answer `default`."""

    def __init__(self, page_state="post", results=None, default="passed", raw=None, error=None, post_text=None):
        self.page_state = page_state
        self.post_text = post_text
        self.results = results or {}
        self.default = default
        self.raw = raw
        self.error = error
        self.prompts = []

    def __call__(self, prompt, response_format="text"):
        self.prompts.append(prompt)
        if self.error:
            raise self.error
        if self.raw is not None:
            return self.raw
        ids = re.findall(r"^- ([a-z][0-9]) \(", prompt, re.M)
        if self.post_text is not None:
            body = self.post_text
        elif self.page_state == "post" and "PAGE START\n" in prompt:
            body = prompt.split("PAGE START\n", 1)[1].rsplit("\nPAGE END", 1)[0]
        else:
            body = ""
        return {"page_state": self.page_state, "post_text": body,
                "items": {i: {"result": self.results.get(i, self.default), "note": "checked"} for i in ids}}


def nondet(web=None, model=None):
    web = web or Web()
    model = model or Model()
    return (patch.object(gl.nondet.web, "render", side_effect=web.render),
            patch.object(gl.nondet, "exec_prompt", side_effect=model))


def create(c, gen=10, who=BRAND, title="Spring launch post", creator="", mentions="@northbrew",
           hashtags="#northbrew, #coffee", disclosure="#ad", min_days=3, deadline_days=7):
    set_caller(who)
    return pay(c, "create_deal", gen * GEN, title, creator, mentions, hashtags, disclosure, min_days, deadline_days)


def accept(c, deal_id, who=CREATOR, value=None):
    d = deal(c, deal_id)
    set_caller(who)
    return pay(c, "accept_deal", int(d["bond"]) if value is None else value, deal_id)


def submit(c, deal_id, who=CREATOR, url=POST_URL):
    set_caller(who)
    return json.loads(c.submit_post(deal_id, url))


def verify(c, deal_id, web=None, model=None, who=KEEPER, wait=True):
    d = deal(c, deal_id)
    if wait and CLOCK_epoch() < int(d["verify_opens_epoch"]):
        CLOCK.to(d["verify_opens_epoch"])
    set_caller(who)
    p1, p2 = nondet(web, model)
    with p1, p2:
        return json.loads(c.verify(deal_id))


def appeal(c, deal_id, who, reason="The caption shows the mention clearly", web=None, model=None, value=None):
    d = deal(c, deal_id)
    set_caller(who)
    p1, p2 = nondet(web, model)
    with p1, p2:
        return pay(c, "appeal", int(d["appeal_bond"]) if value is None else value, deal_id, reason)


def finalize(c, deal_id, who=KEEPER):
    set_caller(who)
    return json.loads(c.finalize(deal_id))


def deal(c, deal_id):
    return json.loads(c.get_deal(deal_id))


def balance(c, address):
    return int(c.get_balance(address))


def CLOCK_epoch():
    return m._epoch_of(CLOCK.now)


def live_deal(c, gen=10, **kw):
    d = create(c, gen=gen, **kw)
    accept(c, d["deal_id"])
    submit(c, d["deal_id"])
    return d["deal_id"]


def user_error(tc, fn, *args):
    with tc.assertRaises(gl.vm.UserError) as ctx:
        fn(*args)
    return str(ctx.exception)
