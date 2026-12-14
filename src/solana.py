"""Solana public JSON-RPC checks: token supply + mint authority."""
import json
import os
import urllib.request

DEFAULT_RPC = "https://api.mainnet-beta.solana.com"


class SolanaClient:
    def __init__(self, rpc_url=None, opener=None):
        self.rpc_url = rpc_url or os.environ.get("SOLANA_RPC_URL", DEFAULT_RPC)
        self._opener = opener or urllib.request.urlopen

    def _call(self, method, params):
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        req = urllib.request.Request(self.rpc_url, data=body)
        req.add_header("content-type", "application/json")
        with self._opener(req, timeout=30) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        if not isinstance(payload, dict):
            raise RuntimeError(f"Solana RPC malformed response: {payload!r}")
        if "error" in payload:
            raise RuntimeError(f"Solana RPC error: {payload['error']}")
        if "result" not in payload:
            raise RuntimeError(f"Solana RPC malformed response (no result): {payload!r}")
        return payload["result"]

    def token_supply(self, mint):
        """Total supply as float (ui amount), or None."""
        result = self._call("getTokenSupply", [mint])
        value = result.get("value") if isinstance(result, dict) else None
        return value.get("uiAmount") if isinstance(value, dict) else None

    def mint_authority_revoked(self, mint):
        """True if mint authority is null (revoked), False if set, None if unknown."""
        result = self._call("getAccountInfo", [mint, {"encoding": "jsonParsed"}])
        value = result.get("value") if isinstance(result, dict) else None
        data = value.get("data") if isinstance(value, dict) else None
        parsed = data.get("parsed") if isinstance(data, dict) else None
        info = parsed.get("info") if isinstance(parsed, dict) else None
        if not isinstance(info, dict):
            return None
        if "mintAuthority" not in info:
            return None
        return info["mintAuthority"] is None
