"""Calibration + supply-caliber regression tests (GPT review 2026-12-14)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.scoring import liquidity_score, onchain_score, score_coin, valuation_score


def coin(circulating, total):
    return {"market_data": {"circulating_supply": circulating, "total_supply": total}}


class TestCalibration(unittest.TestCase):
    def test_liquidity_anchor_points(self):
        self.assertAlmostEqual(liquidity_score(1, 100)[0], 20.0)
        self.assertAlmostEqual(liquidity_score(5, 100)[0], 44.72, places=2)
        self.assertAlmostEqual(liquidity_score(20, 100)[0], 89.44, places=2)
        self.assertEqual(liquidity_score(25, 100)[0], 100.0)

    def test_valuation_anchor_points(self):
        self.assertEqual(valuation_score(100, 100)[0], 100.0)
        self.assertEqual(valuation_score(200, 100)[0], 70.0)
        self.assertAlmostEqual(valuation_score(500, 100)[0], 9.06, places=2)
        self.assertEqual(valuation_score(800, 100)[0], 0.0)


class TestSupplyCaliber(unittest.TestCase):
    def test_total_used_not_circulating(self):
        # On-chain minted supply == total, circulating far below (vesting):
        # like-for-like comparison must read as a match, not a mismatch.
        onchain = {"mint_authority_revoked": True, "supply_onchain": 9000}
        score, note = score_coin(coin(1000, 9000), onchain)["dimensions"]["onchain"]
        self.assertEqual(score, 100.0)
        self.assertIn("matches CoinGecko total supply", note)

    def test_missing_both_supplies_skips_check(self):
        onchain = {"mint_authority_revoked": True, "supply_onchain": 9000}
        score, note = score_coin(coin(None, None), onchain)["dimensions"]["onchain"]
        self.assertEqual(score, 80.0)  # 50 + 30 revoked, supply unchecked
        self.assertNotIn("matches", note)
        self.assertNotIn("mismatch", note)

    def test_circulating_fallback_when_total_missing(self):
        onchain = {"mint_authority_revoked": True, "supply_onchain": 1000}
        score, _note = score_coin(coin(1000, None), onchain)["dimensions"]["onchain"]
        self.assertEqual(score, 100.0)

    def test_zero_or_missing_onchain_supply(self):
        self.assertEqual(onchain_score(True, 0, 1000)[0], 80.0)
        self.assertEqual(onchain_score(True, None, 1000)[0], 80.0)
        self.assertIsNone(onchain_score(None, None, 1000)[0])


if __name__ == "__main__":
    unittest.main()
