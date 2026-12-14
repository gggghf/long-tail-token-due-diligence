# Long Tail Token Due-Diligence Agent

An AI-agent-style due-diligence tool for long-tail crypto tokens, built for the
Superteam × CoinGecko "Long Tail — AI Agents" hackathon track.

CoinGecko market data is the core data source. Solana is the target chain:
the agent resolves a token's Solana mint address (when listed on CoinGecko)
and cross-checks on-chain supply via Solana's public JSON-RPC.

## What it does

Given a CoinGecko coin id (e.g. `bonk`, `jupiter-exchange-solana`), the agent:

1. Fetches market data from CoinGecko (price, market cap, FDV, 24h volume,
   liquidity proxy = volume/market-cap, price changes, ATH drawdown,
   community/developer scores when available).
2. Extracts the Solana mint address from CoinGecko platform data.
3. Queries Solana public RPC (`getTokenSupply`, `getAccountInfo`) to verify
   on-chain supply and mint authority status (revoked mint authority is a
   positive signal).
4. Scores the token across transparent risk dimensions and emits a
   Markdown due-diligence report with every number cited to its source.

## Risk dimensions (0–100, higher = healthier)

- **Liquidity** — 24h volume / market cap ratio.
- **Valuation sanity** — FDV / market cap (unlock overhang proxy).
- **Momentum stability** — 7d/30d price change magnitude (extreme moves penalized).
- **Drawdown** — distance from ATH.
- **On-chain hygiene** — Solana mint authority revoked, supply matches
  CoinGecko circulating supply within tolerance.
- **Community/dev signals** — CoinGecko community & developer scores.

Weights are explicit constants in `src/scoring.py`; no black box.

## Install

Requires Python 3.10+. No third-party packages — standard library only.

```bash
git clone https://github.com/gggghf/long-tail-token-due-diligence.git
cd long-tail-token-due-diligence
python3 demo.py --fixture bonk
```

## Screenshots

Fixture-mode reports (illustrative offline snapshots, not live prices):

![BONK report](docs/bonk.png)
![MoonCat high-risk report](docs/mooncat.png)
![Offline tests](docs/tests.png)

## Usage

```bash
# Demo mode (bundled fixture data, no network, no API key)
# Fixtures: bonk, jupiter, usdc, wif, pyth, mooncat (fictional high-risk example)
# Fixture values are illustrative offline snapshots, not live prices.
python3 demo.py --fixture bonk

# Live mode (CoinGecko public/demo API; set COINGECKO_API_KEY for Analyst plan)
COINGECKO_API_KEY=... python3 demo.py --coin bonk

# JSON output instead of Markdown
python3 demo.py --fixture jupiter --json
```

## How CoinGecko API is used

CoinGecko API v3 is the core market-data source. In live mode the agent calls
`/coins/{id}` for price, market cap, FDV, 24h volume, price changes, ATH
drawdown, community/developer scores, and platform data used to resolve the
token's Solana mint address. Set `COINGECKO_API_KEY` (see `.env.example`) to
use an Analyst/Pro key via the `x-cg-pro-api-key` header; without a key it
uses the public endpoint at low rate. Market data shown in reports is
attributed to CoinGecko.

## How Solana is used

Solana mainnet public JSON-RPC verifies the token on-chain:
`getTokenSupply` for actual supply and `getAccountInfo` for mint-account
state, including whether mint authority has been revoked. The agent
cross-checks on-chain supply against CoinGecko circulating supply and flags
mismatches instead of hiding them.

## Data sources

- CoinGecko API v3 (`/coins/{id}`, `/coins/markets`). Works keyless on the
  public endpoint at low rate; Analyst plan key via `COINGECKO_API_KEY`
  env var (header `x-cg-pro-api-key`) raises limits.
- Solana mainnet public RPC `https://api.mainnet-beta.solana.com`
  (`getTokenSupply`, `getAccountInfo`), override with `SOLANA_RPC_URL`.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

Tests run fully offline against fixtures in `tests/fixtures/` (38 tests:
scoring, boundary/malformed-input handling, mocked CoinGecko/Solana
clients, fixture integrity, and the CLI).

Recording a demo? See `DEMO_SCRIPT.md` (≤3 minutes, fixture-based).

## Status

Hackathon build in progress. Not financial advice; scores are heuristics
over public data.
