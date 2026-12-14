"""Unit tests for DealCourt's deterministic logic.

LLM adjudication runs on GenLayer validators; locally we test everything
around it: score clamping, settlement derivation, amount conservation,
input validation, and lifecycle state transitions. The `genlayer` module
only exists inside GenVM, so a minimal stub is injected before import.
"""

import importlib.util
import json
import sys
import types
import unittest
from pathlib import Path


def load_contract_module():
    genlayer = types.ModuleType("genlayer")
    genlayer.__all__ = ["gl", "TreeMap", "u256", "Address", "allow_storage"]

    class Contract:
        pass

    class Public:
        @staticmethod
        def write(fn):
            return fn

        @staticmethod
        def view(fn):
            return fn

    gl = types.SimpleNamespace(
        Contract=Contract,
        public=Public,
        message=types.SimpleNamespace(
            sender_address=types.SimpleNamespace(
                as_hex="0x0000000000000000000000000000000000000001"
            )
        ),
        nondet=types.SimpleNamespace(exec_prompt=lambda *a, **k: {}),
    )
    genlayer.TreeMap = dict
    genlayer.u256 = int
    genlayer.Address = str
    genlayer.allow_storage = lambda cls: cls
    genlayer.__path__ = []
    sys.modules["genlayer"] = genlayer
    vm = types.ModuleType("genlayer.gl.vm")
    vm.Return = object
    vm.run_nondet_unsafe = lambda leader, validator: leader()
    gl_pkg = types.ModuleType("genlayer.gl")
    gl_pkg.__path__ = []
    gl_pkg.Contract = gl.Contract
    gl_pkg.public = gl.public
    gl_pkg.message = gl.message
    gl_pkg.nondet = gl.nondet
    gl_pkg.vm = vm
    genlayer.gl = gl_pkg
    sys.modules["genlayer.gl"] = gl_pkg
    sys.modules["genlayer.gl.vm"] = vm

    path = Path(__file__).resolve().parent.parent / "contracts" / "dealcourt.py"
    spec = importlib.util.spec_from_file_location("dealcourt", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


dc = load_contract_module()


class SettlementTests(unittest.TestCase):
    def test_full_release_at_threshold(self):
        s = dc._settlement(80, 1000)
        self.assertEqual(s["outcome"], "release")
        self.assertEqual((s["seller_points"], s["buyer_points"]), (1000, 0))

    def test_full_refund_at_threshold(self):
        s = dc._settlement(20, 1000)
        self.assertEqual(s["outcome"], "refund")
        self.assertEqual((s["seller_points"], s["buyer_points"]), (0, 1000))

    def test_split_is_proportional_and_conserves_amount(self):
        s = dc._settlement(55, 999)
        self.assertEqual(s["outcome"], "split")
        self.assertEqual(s["seller_points"] + s["buyer_points"], 999)
        self.assertEqual(s["seller_points"], 999 * 55 // 100)

    def test_scores_are_clamped(self):
        self.assertEqual(dc._clamp_percent(250), 100)
        self.assertEqual(dc._clamp_percent(-5), 0)
        self.assertEqual(dc._clamp_percent("junk"), 0)
        self.assertEqual(dc._clamp_percent(None), 0)

    def test_normalize_derives_outcome_not_model(self):
        # Even if the model claims a winner, outcome comes from the score.
        j = dc._normalize(
            {"fulfillment": 95, "quality": 10, "reasoning": "done",
             "outcome": "refund"},
            500,
        )
        self.assertEqual(j["outcome"], "release")
        self.assertEqual(j["seller_points"], 500)


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.court = dc.DealCourt.__new__(dc.DealCourt)
        self.court.deals = {}
        self.court.count = 0

    def _deal(self):
        raw = self.court.create_deal(
            "buyer-agent", "seller-agent",
            "Deliver a 500-word market summary with sources by Friday.",
            1000,
        )
        return json.loads(raw)

    def test_happy_path_states(self):
        deal = self._deal()
        self.assertEqual(deal["status"], "funded")
        self.assertEqual(deal["judge"], "GenLayer")
        deal = json.loads(self.court.submit_delivery(
            "1", "Summary delivered at https://example.com/report with sources."))
        self.assertEqual(deal["status"], "delivered")
        deal = json.loads(self.court.open_dispute(
            "1", "Only 200 words and no sources were included in the summary."))
        self.assertEqual(deal["status"], "disputed")

    def test_adjudicate_requires_dispute(self):
        self._deal()
        with self.assertRaises(Exception):
            self.court.adjudicate("1")

    def test_delivery_after_dispute_rejected(self):
        self._deal()
        self.court.open_dispute("1", "Nothing was delivered by the deadline at all.")
        with self.assertRaises(Exception):
            self.court.submit_delivery("1", "Late delivery evidence posted here now.")

    def test_input_validation(self):
        with self.assertRaises(Exception):
            self.court.create_deal("b", "s", "short", 100)
        with self.assertRaises(Exception):
            self.court.create_deal("b", "s", "x" * 30, 0)
        with self.assertRaises(Exception):
            self.court.create_deal("b", "s", "x" * 30, 10**9)


if __name__ == "__main__":
    unittest.main()
