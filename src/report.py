"""Render a due-diligence report (Markdown) from coin + scoring data."""
import math


def _fmt_usd(x):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return "n/a"
    if abs(x) >= 1e9:
        return f"${x/1e9:.2f}B"
    if abs(x) >= 1e6:
        return f"${x/1e6:.2f}M"
    if abs(x) >= 1e3:
        return f"${x/1e3:.2f}K"
    return f"${x:.6g}"


def verdict(overall):
    if isinstance(overall, bool) or not isinstance(overall, (int, float)) or not math.isfinite(overall):
        return "INSUFFICIENT DATA"
    if overall >= 70:
        return "RELATIVELY HEALTHY"
    if overall >= 50:
        return "MIXED — dig deeper"
    if overall >= 35:
        return "RISKY"
    return "HIGH RISK"


def render_markdown(coin, scored, mint=None, onchain=None):
    if not isinstance(coin, dict):
        coin = {}
    md = coin.get("market_data")
    if not isinstance(md, dict):
        md = {}

    def usd(d):
        return d.get("usd") if isinstance(d, dict) else None

    name = coin.get("name") or coin.get("id") or "?"
    symbol = str(coin.get("symbol") or "").upper()
    lines = [
        f"# Due Diligence: {name} ({symbol})",
        "",
        f"**Verdict: {verdict(scored['overall'])}**"
        + (f" — overall score {scored['overall']:.1f}/100" if scored["overall"] is not None else ""),
        "",
        "## Market snapshot (CoinGecko)",
        f"- Price: {_fmt_usd(usd(md.get('current_price')))}",
        f"- Market cap: {_fmt_usd(usd(md.get('market_cap')))} (rank {coin.get('market_cap_rank', 'n/a')})",
        f"- FDV: {_fmt_usd(usd(md.get('fully_diluted_valuation')))}",
        f"- 24h volume: {_fmt_usd(usd(md.get('total_volume')))}",
        f"- 7d / 30d change: {md.get('price_change_percentage_7d', 'n/a')}% / {md.get('price_change_percentage_30d', 'n/a')}%",
    ]
    if mint:
        lines += ["", "## Solana", f"- Mint: `{mint}`"]
        if onchain:
            lines.append(f"- On-chain supply: {onchain.get('supply_onchain', 'n/a')}")
            lines.append(f"- Mint authority revoked: {onchain.get('mint_authority_revoked', 'unknown')}")
    lines += ["", "## Risk dimensions"]
    for key, (score, note) in scored["dimensions"].items():
        s = f"{score:.1f}" if score is not None else "n/a"
        lines.append(f"- **{key}**: {s}/100 — {note}")
    lines += [
        "",
        "_Sources: CoinGecko API, Solana public RPC. Heuristic scores, not financial advice._",
    ]
    return "\n".join(lines) + "\n"
