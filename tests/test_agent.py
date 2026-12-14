import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.coingecko import solana_mint
from src.report import render_markdown, verdict
from src.scoring import (
    liquidity_score,
    onchain_score,
    score_coin,
    valuation_score,
)

FIX = os.path.join(os.path.dirname(__file__), "fixtures")


def load(name):
    with open(os.path.join(FIX, f"{name}.json")) as f:
        return json.load(f)


class TestScoring(unittest.TestCase):
    def test_liquidity_monotonic(self):
        low, _ = liquidity_score(1e6, 1e9)
        high, _ = liquidity_score(2e8, 1e9)
        self.assertLess(low, high)
        self.assertIsNone(liquidity_score(None, 1e9)[0])

    def test_valuation_penalizes_overhang(self):
        fair, _ = valuation_score(1e9, 1e9)
        heavy, _ = valuation_score(6e9, 1e9)
        self.assertGreater(fair, heavy)

    def test_onchain_revoked_beats_active(self):
        revoked, _ = onchain_score(True, 100, 100)
        active, _ = onchain_score(False, 100, 100)
        self.assertGreater(revoked, active)
        self.assertIsNone(onchain_score(None, None, None)[0])

    def test_fixture_overall_in_range(self):
        for name in ("bonk", "jupiter"):
            data = load(name)
            scored = score_coin(data["coin"], data["onchain"])
            self.assertIsNotNone(scored["overall"], name)
            self.assertGreaterEqual(scored["overall"], 0)
            self.assertLessEqual(scored["overall"], 100)

    def test_missing_data_degrades_gracefully(self):
        scored = score_coin({"id": "x", "market_data": {}}, None)
        self.assertIsNone(scored["overall"])
        self.assertEqual(verdict(None), "INSUFFICIENT DATA")


class TestReport(unittest.TestCase):
    def test_mint_extraction(self):
        data = load("bonk")
        self.assertEqual(
            solana_mint(data["coin"]),
            "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
        )
        self.assertIsNone(solana_mint({"platforms": {}}))

    def test_markdown_contains_key_sections(self):
        data = load("jupiter")
        scored = score_coin(data["coin"], data["onchain"])
        md = render_markdown(data["coin"], scored, mint=solana_mint(data["coin"]), onchain=data["onchain"])
        for needle in ("Due Diligence: Jupiter (JUP)", "Verdict:", "Risk dimensions", "CoinGecko"):
            self.assertIn(needle, md)


if __name__ == "__main__":
    unittest.main()
