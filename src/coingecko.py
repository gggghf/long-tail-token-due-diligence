"""CoinGecko API client (public/demo keyless, Analyst key via env)."""
import json
import os
import urllib.parse
import urllib.request

PUBLIC_BASE = "https://api.coingecko.com/api/v3"
PRO_BASE = "https://pro-api.coingecko.com/api/v3"


class CoinGeckoClient:
    def __init__(self, api_key=None, opener=None):
        self.api_key = api_key if api_key is not None else os.environ.get("COINGECKO_API_KEY")
        self.base = PRO_BASE if self.api_key else PUBLIC_BASE
        self._opener = opener or urllib.request.urlopen

    def _get(self, path):
        req = urllib.request.Request(self.base + path)
        req.add_header("accept", "application/json")
        if self.api_key:
            req.add_header("x-cg-pro-api-key", self.api_key)
        with self._opener(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def coin(self, coin_id):
        """Full coin detail incl. market_data, platforms, scores."""
        return self._get(
            f"/coins/{urllib.parse.quote(str(coin_id), safe='')}?localization=false&tickers=false"
            "&market_data=true&community_data=true&developer_data=true&sparkline=false"
        )


def solana_mint(coin_payload):
    """Extract Solana mint address from a CoinGecko coin payload, or None."""
    if not isinstance(coin_payload, dict):
        return None
    platforms = coin_payload.get("platforms")
    if not isinstance(platforms, dict):
        return None
    mint = platforms.get("solana")
    if not isinstance(mint, str):
        return None
    return mint.strip() or None
