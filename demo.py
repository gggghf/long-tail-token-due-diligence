#!/usr/bin/env python3
"""Long Tail token due-diligence agent — demo CLI.

Fixture mode (offline):  python3 demo.py --fixture bonk
Live mode (CoinGecko):   python3 demo.py --coin bonk
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.coingecko import CoinGeckoClient, solana_mint
from src.report import render_markdown, verdict
from src.scoring import score_coin
from src.solana import SolanaClient

FIXTURE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests", "fixtures")


def available_fixtures():
    if not os.path.isdir(FIXTURE_DIR):
        return []
    return sorted(f[:-5] for f in os.listdir(FIXTURE_DIR) if f.endswith(".json"))


def load_fixture(name):
    # Fixture names are bare identifiers; reject path separators/traversal.
    if not name or os.path.basename(name) != name or name in (".", ".."):
        raise ValueError(f"invalid fixture name: {name!r}")
    path = os.path.join(FIXTURE_DIR, f"{name}.json")
    if not os.path.isfile(path):
        raise FileNotFoundError(
            f"unknown fixture {name!r}; available: {', '.join(available_fixtures())}"
        )
    with open(path) as f:
        data = json.load(f)
    return data["coin"], data.get("onchain")


def load_live(coin_id):
    coin = CoinGeckoClient().coin(coin_id)
    mint = solana_mint(coin)
    onchain = None
    if mint:
        rpc = SolanaClient()
        onchain = {
            "supply_onchain": rpc.token_supply(mint),
            "mint_authority_revoked": rpc.mint_authority_revoked(mint),
        }
    return coin, onchain


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--fixture", help="offline fixture name (see tests/fixtures/)")
    group.add_argument("--coin", help="CoinGecko coin id for live lookup")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of Markdown")
    args = ap.parse_args()

    try:
        coin, onchain = load_fixture(args.fixture) if args.fixture else load_live(args.coin)
    except (FileNotFoundError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    mint = solana_mint(coin)
    scored = score_coin(coin, onchain)

    if args.json:
        print(json.dumps({
            "coin": coin.get("id"),
            "solana_mint": mint,
            "overall": scored["overall"],
            "verdict": verdict(scored["overall"]),
            "dimensions": {k: {"score": v[0], "note": v[1]} for k, v in scored["dimensions"].items()},
        }, indent=2))
    else:
        print(render_markdown(coin, scored, mint=mint, onchain=onchain))


if __name__ == "__main__":
    sys.exit(main())
