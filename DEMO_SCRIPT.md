# Demo Recording Script (≤ 3 minutes)

Target runtime **2:45**. Fixture mode is the main take: it needs no network
and no API key, so the recording cannot fail on rate limits. Fixture values
are illustrative offline snapshots, not live prices — say so on camera
(the honesty line is scripted below). An optional live segment is at the end.

## Pre-flight (before recording)

1. Terminal in the project root, font size large enough to read at 720p,
   window maximized, notifications off.
2. Run once to confirm everything is green, then `clear`:
   ```bash
   python3 -m unittest discover -s tests   # expect: Ran 44 tests ... OK
   ```
3. Have these commands ready to paste (don't type them live):
   ```bash
   python3 demo.py --fixture bonk
   python3 demo.py --fixture mooncat
   python3 demo.py --fixture usdc --json
   python3 -m unittest discover -s tests
   ```

## Script

### 0:00–0:25 — Problem + what it is

**Screen:** README title / empty terminal.
**Say:**
> "Long-tail Solana tokens are where due diligence matters most and data is
> thinnest. This agent takes a CoinGecko coin id, pulls market data from
> CoinGecko, resolves the token's Solana mint, cross-checks supply and mint
> authority on-chain via Solana RPC, and produces a transparent risk report —
> every score shows the number behind it. No black box."

### 0:25–1:05 — Healthy-ish token (BONK fixture)

**Run:** `python3 demo.py --fixture bonk`
**Say (while pointing at the output):**
> "For the recording I'm using bundled fixture snapshots so it runs offline;
> live mode is one flag change. BONK scores 72 out of 100 — relatively
> healthy. Note the split: liquidity and valuation are solid, mint authority
> is revoked and on-chain supply matches CoinGecko, but drawdown is 17 —
> it's still about 79% below its all-time high. The report shows both sides
> instead of one magic number."

### 1:05–1:50 — High-risk contrast (MoonCat, fictional)

**Run:** `python3 demo.py --fixture mooncat`
**Say:**
> "Now the opposite archetype — MoonCat is a fictional example built to look
> like a typical long-tail trap. Score: 14, high risk. FDV is twenty times
> market cap, so a huge unlock overhang. It pumped 900% in a month. Mint
> authority is still active, on-chain supply disagrees with CoinGecko by
> 36%, and there's no community data at all — which the agent reports as
> missing instead of inventing a score."

### 1:50–2:20 — JSON mode + a nuance (USDC)

**Run:** `python3 demo.py --fixture usdc --json`
**Say:**
> "Same engine, JSON out, so another agent or a dashboard can consume it.
> USDC scores 76 — and notice on-chain is only 40, because Circle keeps mint
> authority by design. The heuristic flags it; a human reads the note and
> judges. That's the intended division of labor."

### 2:20–2:45 — Tests + close

**Run:** `python3 -m unittest discover -s tests`
**Say:**
> "44 offline tests cover the scoring boundaries, malformed API payloads,
> both API clients with mocked transports, and the CLI. Weights are explicit
> constants in `src/scoring.py`. It's heuristic screening over public
> CoinGecko and Solana data — a first pass that tells you where to dig,
> not financial advice."

**End screen / last frame:** hold on `Ran 44 tests ... OK` for 2 seconds.

## Optional live segment (only if pre-checked)

Before recording, verify live mode works from your network/key:

```bash
python3 demo.py --coin bonk
```

If it returns a report, you may swap the 0:25 segment's command for the live
one and drop the fixture disclaimer sentence; expect the score to differ
from 72.2 (live data moves) — narrate the number you actually see. If it
errors or rate-limits, record the fixture version as scripted; do not debug
on camera.

## Do / don't

- Do say "fixture snapshot" once, early — judges reward the honesty and it
  pre-empts "those prices are stale".
- Don't show an API key, `.env`, or shell history on screen.
- Don't read the whole report aloud; point at verdict, two dimensions, close.
- If a command output scrolls past, scroll back rather than re-running.
