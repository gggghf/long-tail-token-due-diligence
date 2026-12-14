"""Boundary / malformed-input / client-mock / CLI tests. Fully offline."""
import json
import os
import re
import subprocess
import sys
import unittest
import urllib.error

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.coingecko import PRO_BASE, PUBLIC_BASE, CoinGeckoClient, solana_mint
from src.report import _fmt_usd, render_markdown, verdict
from src.scoring import (
    WEIGHTS,
    community_score,
    drawdown_score,
    liquidity_score,
    momentum_score,
    onchain_score,
    score_coin,
    valuation_score,
)
from src.solana import SolanaClient

ROOT = os.path.join(os.path.dirname(__file__), "..")
FIX = os.path.join(os.path.dirname(__file__), "fixtures")
NAN, INF = float("nan"), float("inf")
BASE58 = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")


def load(name):
    with open(os.path.join(FIX, f"{name}.json")) as f:
        return json.load(f)


class FakeResp:
    def __init__(self, body):
        self._body = body if isinstance(body, bytes) else json.dumps(body).encode()

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def fake_opener(body, captured):
    def opener(req, timeout=None):
        captured["req"] = req
        captured["timeout"] = timeout
        return FakeResp(body)

    return opener


class TestScoringBoundaries(unittest.TestCase):
    def test_weights_sum_to_one(self):
        self.assertAlmostEqual(sum(WEIGHTS.values()), 1.0)
        self.assertEqual(set(WEIGHTS), set(score_coin({})["dimensions"]))

    def test_liquidity_boundaries(self):
        self.assertEqual(liquidity_score(0, 1e9)[0], 0.0)  # dead market scores 0
        self.assertEqual(liquidity_score(1e12, 1e9)[0], 100.0)  # clamped
        for vol, mcap in [(-1, 1e9), (1e6, 0), (1e6, -5), (None, 1e9), (1e6, None),
                          (NAN, 1e9), (1e6, INF), ("1e6", 1e9), (True, 1e9)]:
            self.assertIsNone(liquidity_score(vol, mcap)[0], (vol, mcap))

    def test_valuation_boundaries(self):
        self.assertEqual(valuation_score(1e9, 1e9)[0], 100.0)
        self.assertEqual(valuation_score(5e8, 1e9)[0], 100.0)  # FDV<mcap anomaly, capped
        self.assertEqual(valuation_score(1e12, 1e9)[0], 0.0)  # clamped
        for fdv, mcap in [(0, 1e9), (-1, 1e9), (1e9, 0), (None, 1e9), (NAN, 1e9), ("x", 1e9)]:
            self.assertIsNone(valuation_score(fdv, mcap)[0], (fdv, mcap))

    def test_momentum_boundaries(self):
        self.assertEqual(momentum_score(0, 0)[0], 100.0)
        self.assertAlmostEqual(momentum_score(None, -50)[0], 55.0)
        self.assertAlmostEqual(momentum_score(NAN, 10)[0], 91.0)  # NaN leg ignored
        self.assertEqual(momentum_score(500, -900)[0], 0.0)  # clamped
        self.assertIsNone(momentum_score(None, None)[0])
        self.assertIsNone(momentum_score(NAN, INF)[0])
        self.assertIsNone(momentum_score("5", None)[0])

    def test_drawdown_boundaries(self):
        self.assertEqual(drawdown_score(0)[0], 60.0)
        self.assertAlmostEqual(drawdown_score(-100)[0], 5.0)
        self.assertEqual(drawdown_score(200)[0], 100.0)  # clamped
        self.assertEqual(drawdown_score(-200)[0], 0.0)  # clamped
        for bad in (None, NAN, INF, "-50"):
            self.assertIsNone(drawdown_score(bad)[0], bad)

    def test_onchain_tiers(self):
        self.assertEqual(onchain_score(True, 100, 100)[0], 100.0)
        self.assertEqual(onchain_score(False, 100, 100)[0], 40.0)
        self.assertEqual(onchain_score(True, None, None)[0], 80.0)
        self.assertEqual(onchain_score(None, 100, 100)[0], 70.0)
        mid, note = onchain_score(True, 140, 100)  # 29% apart: no bonus/penalty
        self.assertEqual(mid, 80.0)
        self.assertIn("differs", note)
        self.assertEqual(onchain_score(True, 300, 100)[0], 60.0)  # >50% mismatch
        self.assertEqual(onchain_score(None, 100, None)[0], 50.0)  # partial data
        self.assertIsNone(onchain_score(None, None, 100)[0])
        # Negative/zero supply is invalid data, not a mismatch signal.
        self.assertEqual(onchain_score(True, -100, 100)[0], 80.0)
        self.assertEqual(onchain_score(True, 0, 100)[0], 80.0)

    def test_community_boundaries(self):
        self.assertEqual(community_score(150, 150)[0], 100.0)
        self.assertEqual(community_score(-10, -10)[0], 0.0)
        self.assertEqual(community_score(80, None)[0], 80.0)
        self.assertEqual(community_score(NAN, 60)[0], 60.0)
        self.assertIsNone(community_score(None, None)[0])
        self.assertIsNone(community_score("high", None)[0])

    def test_score_coin_malformed_payloads(self):
        for coin, onchain in [(None, None), ([], None), ("bonk", None),
                              ({"market_data": "x"}, None),
                              ({"market_data": {"market_cap": "x"}}, "y"),
                              ({"market_data": {"market_cap": {"usd": NAN}}}, None)]:
            scored = score_coin(coin, onchain)
            self.assertIsNone(scored["overall"], coin)
            self.assertTrue(all(v[0] is None for v in scored["dimensions"].values()))

    def test_score_coin_partial_data_renormalizes(self):
        scored = score_coin({"community_score": 80}, None)
        self.assertEqual(scored["overall"], 80.0)  # only available dimension counts


class TestReportBoundaries(unittest.TestCase):
    def test_verdict_thresholds(self):
        cases = [(100, "RELATIVELY HEALTHY"), (70, "RELATIVELY HEALTHY"),
                 (69.99, "MIXED — dig deeper"), (50, "MIXED — dig deeper"),
                 (49.99, "RISKY"), (35, "RISKY"), (34.99, "HIGH RISK"),
                 (0, "HIGH RISK"), (None, "INSUFFICIENT DATA"),
                 (NAN, "INSUFFICIENT DATA"), ("70", "INSUFFICIENT DATA")]
        for overall, expected in cases:
            self.assertEqual(verdict(overall), expected, overall)

    def test_fmt_usd(self):
        self.assertEqual(_fmt_usd(None), "n/a")
        self.assertEqual(_fmt_usd("5"), "n/a")
        self.assertEqual(_fmt_usd(999), "$999")
        self.assertEqual(_fmt_usd(1500), "$1.50K")
        self.assertEqual(_fmt_usd(2.5e6), "$2.50M")
        self.assertEqual(_fmt_usd(3e9), "$3.00B")
        self.assertEqual(_fmt_usd(0.0000123), "$1.23e-05")

    def test_render_missing_everything(self):
        md = render_markdown(None, score_coin(None))
        self.assertIn("INSUFFICIENT DATA", md)
        self.assertIn("n/a", md)
        self.assertNotIn("## Solana", md)

    def test_render_mint_without_onchain(self):
        data = load("bonk")
        md = render_markdown(data["coin"], score_coin(data["coin"]),
                              mint=solana_mint(data["coin"]), onchain=None)
        self.assertIn("## Solana", md)
        self.assertNotIn("On-chain supply", md)


class TestMintExtraction(unittest.TestCase):
    def test_variants(self):
        self.assertIsNone(solana_mint(None))
        self.assertIsNone(solana_mint([]))
        self.assertIsNone(solana_mint({"platforms": "solana"}))
        self.assertIsNone(solana_mint({"platforms": {"solana": ""}}))
        self.assertIsNone(solana_mint({"platforms": {"solana": 123}}))
        self.assertIsNone(solana_mint({"platforms": {"ethereum": "0xabc"}}))
        self.assertEqual(solana_mint({"platforms": {"solana": "  Abc  "}}), "Abc")


class TestCoinGeckoClient(unittest.TestCase):
    def test_keyless_uses_public_base_without_key_header(self):
        cap = {}
        client = CoinGeckoClient(api_key="", opener=fake_opener({"id": "bonk"}, cap))
        self.assertEqual(client.coin("bonk"), {"id": "bonk"})
        self.assertTrue(cap["req"].full_url.startswith(PUBLIC_BASE + "/coins/bonk?"))
        self.assertIsNone(cap["req"].get_header("X-cg-pro-api-key"))

    def test_key_uses_pro_base_and_header(self):
        cap = {}
        client = CoinGeckoClient(api_key="test-key", opener=fake_opener({}, cap))
        client.coin("bonk")
        self.assertTrue(cap["req"].full_url.startswith(PRO_BASE + "/coins/bonk?"))
        self.assertEqual(cap["req"].get_header("X-cg-pro-api-key"), "test-key")

    def test_coin_id_is_url_quoted(self):
        cap = {}
        CoinGeckoClient(api_key="", opener=fake_opener({}, cap)).coin("a/b c?d=e")
        self.assertIn("/coins/a%2Fb%20c%3Fd%3De?", cap["req"].full_url)

    def test_invalid_json_raises(self):
        client = CoinGeckoClient(api_key="", opener=fake_opener(b"<html>nope", {}))
        with self.assertRaises(json.JSONDecodeError):
            client.coin("bonk")

    def test_http_error_propagates(self):
        def opener(req, timeout=None):
            raise urllib.error.HTTPError(req.full_url, 429, "rate limited", None, None)

        with self.assertRaises(urllib.error.HTTPError):
            CoinGeckoClient(api_key="", opener=opener).coin("bonk")


class TestSolanaClient(unittest.TestCase):
    def client(self, body, cap=None):
        return SolanaClient(rpc_url="https://rpc.example", opener=fake_opener(body, cap if cap is not None else {}))

    def test_token_supply(self):
        cap = {}
        c = self.client({"result": {"value": {"uiAmount": 123.5}}}, cap)
        self.assertEqual(c.token_supply("Mint111"), 123.5)
        sent = json.loads(cap["req"].data.decode())
        self.assertEqual(sent["method"], "getTokenSupply")
        self.assertEqual(sent["params"], ["Mint111"])

    def test_token_supply_missing_value(self):
        self.assertIsNone(self.client({"result": {"value": None}}).token_supply("M"))
        self.assertIsNone(self.client({"result": None}).token_supply("M"))

    def test_mint_authority_revoked_variants(self):
        def body(info):
            return {"result": {"value": {"data": {"parsed": {"info": info}}}}}

        self.assertIs(self.client(body({"mintAuthority": None})).mint_authority_revoked("M"), True)
        self.assertIs(self.client(body({"mintAuthority": "Auth111"})).mint_authority_revoked("M"), False)
        self.assertIsNone(self.client(body({})).mint_authority_revoked("M"))
        self.assertIsNone(self.client({"result": {"value": None}}).mint_authority_revoked("M"))

    def test_rpc_error_and_malformed_raise(self):
        with self.assertRaises(RuntimeError):
            self.client({"error": {"code": -32602, "message": "bad mint"}}).token_supply("M")
        with self.assertRaises(RuntimeError):
            self.client({"jsonrpc": "2.0"}).token_supply("M")  # no result
        with self.assertRaises(RuntimeError):
            self.client([1, 2, 3]).token_supply("M")  # not a dict


class TestFixtures(unittest.TestCase):
    EXPECTED_VERDICTS = {
        "bonk": "RELATIVELY HEALTHY",
        "jupiter": "MIXED — dig deeper",
        "usdc": "RELATIVELY HEALTHY",
        "wif": "MIXED — dig deeper",
        "pyth": "MIXED — dig deeper",
        "mooncat": "HIGH RISK",
    }

    def test_all_fixtures_well_formed(self):
        names = sorted(f[:-5] for f in os.listdir(FIX) if f.endswith(".json"))
        self.assertGreaterEqual(len(names), 6)
        for name in names:
            with self.subTest(fixture=name):
                data = load(name)
                self.assertIn("not live", data["_fixture_note"])
                coin = data["coin"]
                for field in ("id", "symbol", "name", "market_data"):
                    self.assertIn(field, coin)
                self.assertRegex(solana_mint(coin), BASE58)
                scored = score_coin(coin, data.get("onchain"))
                self.assertIsNotNone(scored["overall"])
                self.assertTrue(0 <= scored["overall"] <= 100)
                for score, _note in scored["dimensions"].values():
                    self.assertTrue(score is None or 0 <= score <= 100)

    def test_expected_verdicts(self):
        for name, expected in self.EXPECTED_VERDICTS.items():
            data = load(name)
            overall = score_coin(data["coin"], data["onchain"])["overall"]
            self.assertEqual(verdict(overall), expected, name)

    def test_archetype_signals(self):
        # Fictional high-risk archetype: active mint authority, no community data.
        moon = load("mooncat")
        dims = score_coin(moon["coin"], moon["onchain"])["dimensions"]
        self.assertIsNone(dims["community"][0])
        self.assertIn("ACTIVE", dims["onchain"][1])
        self.assertEqual(dims["momentum"][0], 0.0)
        # Stablecoin nuance: issuer mint authority is active by design -> 40.
        usdc = load("usdc")
        self.assertEqual(
            score_coin(usdc["coin"], usdc["onchain"])["dimensions"]["onchain"][0], 40.0)
        # Unlock-overhang archetype scores worse on valuation than BONK.
        pyth_val = score_coin(load("pyth")["coin"], load("pyth")["onchain"])["dimensions"]["valuation"][0]
        bonk_val = score_coin(load("bonk")["coin"], load("bonk")["onchain"])["dimensions"]["valuation"][0]
        self.assertLess(pyth_val, bonk_val)


class TestCli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, os.path.join(ROOT, "demo.py"), *args],
            capture_output=True, text=True, timeout=30)

    def test_each_fixture_json(self):
        for name in TestFixtures.EXPECTED_VERDICTS:
            with self.subTest(fixture=name):
                proc = self.run_cli("--fixture", name, "--json")
                self.assertEqual(proc.returncode, 0, proc.stderr)
                out = json.loads(proc.stdout)
                self.assertTrue(0 <= out["overall"] <= 100)
                self.assertRegex(out["solana_mint"], BASE58)

    def test_markdown_high_risk(self):
        proc = self.run_cli("--fixture", "mooncat")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("HIGH RISK", proc.stdout)
        self.assertIn("fictional", proc.stdout)

    def test_unknown_fixture_friendly_error(self):
        proc = self.run_cli("--fixture", "nope")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("available:", proc.stderr)
        self.assertIn("bonk", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def test_fixture_path_traversal_rejected(self):
        proc = self.run_cli("--fixture", "../demo")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("invalid fixture name", proc.stderr)

    def test_argparse_guards(self):
        self.assertEqual(self.run_cli().returncode, 2)
        self.assertEqual(
            self.run_cli("--fixture", "bonk", "--coin", "bonk").returncode, 2)


if __name__ == "__main__":
    unittest.main()
