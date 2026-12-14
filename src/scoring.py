"""Transparent heuristic scoring over CoinGecko + Solana data.

Each dimension returns (score 0-100 or None if data missing, note).
Overall = weighted mean over available dimensions.

Malformed inputs (None, non-numeric, NaN/inf, negative amounts where a
negative is impossible) degrade to a missing dimension instead of
crashing or silently scoring 100.
"""
import math

WEIGHTS = {
    "liquidity": 0.25,
    "valuation": 0.20,
    "momentum": 0.15,
    "drawdown": 0.10,
    "onchain": 0.20,
    "community": 0.10,
}


def _clamp(x):
    return max(0.0, min(100.0, x))


def _num(x):
    """Finite float for int/float input, else None (bools excluded)."""
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return None
    x = float(x)
    return x if math.isfinite(x) else None


def liquidity_score(volume_24h, market_cap):
    volume_24h, market_cap = _num(volume_24h), _num(market_cap)
    if volume_24h is None or market_cap is None or volume_24h < 0 or market_cap <= 0:
        return None, "volume/market-cap unavailable"
    ratio = volume_24h / market_cap
    # ratio 0 -> 0 (dead market), 0.01 -> 20, 0.05 -> ~44.7, 0.20 -> ~89.4, 0.25+ -> 100
    score = _clamp(200 * (ratio ** 0.5))
    return score, f"24h volume / market cap = {ratio:.3f}"


def valuation_score(fdv, market_cap):
    fdv, market_cap = _num(fdv), _num(market_cap)
    if fdv is None or market_cap is None or fdv <= 0 or market_cap <= 0:
        return None, "FDV/market-cap unavailable"
    ratio = fdv / market_cap
    # ratio 1 -> 100, 2 -> 70, 5 -> ~9.1, >=~7.2 -> 0 (clamped)
    score = _clamp(100 - 30 * (ratio - 1) ** 0.8) if ratio >= 1 else 100.0
    return score, f"FDV / market cap = {ratio:.2f} (unlock overhang proxy)"


def momentum_score(change_7d, change_30d):
    moves = [abs(c) for c in (_num(change_7d), _num(change_30d)) if c is not None]
    if not moves:
        return None, "price-change data unavailable"
    worst = max(moves)
    # |move| 10% -> 90, 50% -> 50, 100%+ -> ~10
    score = _clamp(100 - worst * 0.9)
    return score, f"largest |7d/30d move| = {worst:.1f}%"


def drawdown_score(ath_change_pct):
    ath_change_pct = _num(ath_change_pct)
    if ath_change_pct is None:
        return None, "ATH data unavailable"
    # 0% (at ATH) -> 60 (not max: chasing tops is risky), -50% -> 50, -90% -> 10
    score = _clamp(60 + ath_change_pct * 0.55)
    return score, f"{ath_change_pct:.1f}% from ATH"


def onchain_score(mint_authority_revoked, supply_onchain, reference_supply):
    """reference_supply: CoinGecko total supply (fallback: circulating).

    Solana getTokenSupply returns total minted supply, so the like-for-like
    CoinGecko figure is total_supply, not circulating_supply (which excludes
    locked/vesting tokens and would fake a mismatch for e.g. JUP/PYTH).
    """
    supply_onchain, reference_supply = _num(supply_onchain), _num(reference_supply)
    if mint_authority_revoked is None and supply_onchain is None:
        return None, "no Solana on-chain data"
    score = 50.0
    notes = []
    if mint_authority_revoked is True:
        score += 30
        notes.append("mint authority revoked")
    elif mint_authority_revoked is False:
        score -= 30
        notes.append("mint authority ACTIVE (inflation risk)")
    if supply_onchain and reference_supply and supply_onchain > 0 and reference_supply > 0:
        rel = abs(supply_onchain - reference_supply) / max(supply_onchain, reference_supply)
        if rel < 0.05:
            score += 20
            notes.append("on-chain supply matches CoinGecko total supply")
        elif rel > 0.5:
            score -= 20
            notes.append(f"supply mismatch vs CoinGecko ({rel:.0%} apart)")
        else:
            notes.append(f"supply differs from CoinGecko by {rel:.0%}")
    return _clamp(score), "; ".join(notes) or "partial on-chain data"


def community_score(community, developer):
    vals = [v for v in (_num(community), _num(developer)) if v is not None]
    if not vals:
        return None, "community/developer scores unavailable"
    return _clamp(sum(vals) / len(vals)), f"CoinGecko community={community}, developer={developer}"


def score_coin(coin, onchain=None):
    """coin: CoinGecko /coins/{id} payload. onchain: dict or None.

    Returns dict with per-dimension (score, note) and weighted overall.
    Non-dict payloads degrade to all-dimensions-missing.
    """
    if not isinstance(coin, dict):
        coin = {}
    md = coin.get("market_data")
    if not isinstance(md, dict):
        md = {}

    def usd(d):
        return d.get("usd") if isinstance(d, dict) else None

    if not isinstance(onchain, dict):
        onchain = {}
    dims = {
        "liquidity": liquidity_score(usd(md.get("total_volume")), usd(md.get("market_cap"))),
        "valuation": valuation_score(usd(md.get("fully_diluted_valuation")), usd(md.get("market_cap"))),
        "momentum": momentum_score(md.get("price_change_percentage_7d"), md.get("price_change_percentage_30d")),
        "drawdown": drawdown_score(usd(md.get("ath_change_percentage"))),
        "onchain": onchain_score(
            onchain.get("mint_authority_revoked"),
            onchain.get("supply_onchain"),
            # Like-for-like: on-chain minted supply vs CoinGecko total
            # supply; circulating only as fallback when total is missing.
            md.get("total_supply") or md.get("circulating_supply"),
        ),
        "community": community_score(coin.get("community_score"), coin.get("developer_score")),
    }
    avail = {k: v for k, v in dims.items() if v[0] is not None}
    if avail:
        overall = sum(WEIGHTS[k] * v[0] for k, v in avail.items()) / sum(WEIGHTS[k] for k in avail)
    else:
        overall = None
    return {"dimensions": dims, "overall": overall}
