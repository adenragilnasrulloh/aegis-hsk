"""Aegis — natural-language policy parser.

Turns a policy written in Indonesian/English into the dict the agent and the
vault use. Rule-based first (deterministic, free); a Gemini-backed parse can
replace it later — see parse_with_gemini().

Example input:
  "Jaga 50% USDT / 30% WHSK / 20% WBTC, rebalance kalau meleset >5%,
   maks 100 USDT per trade, maks 500 USDT per hari, slippage maks 1%"
"""

import re

TOKEN_ALIASES = {
    "usdt": "USDT", "tether": "USDT",
    "whsk": "WHSK", "hsk": "WHSK",
    "wbtc": "WBTC", "btc": "WBTC",
    "weth": "WETH", "eth": "WETH",
    "usdce": "USDCe", "usdc": "USDCe",
}


def parse_policy(text: str) -> dict:
    targets = {}
    for pct, sym in re.findall(r"(\d+(?:[.,]\d+)?)\s*%\s*([A-Za-z]{3,6})", text):
        token = TOKEN_ALIASES.get(sym.lower())
        if token:
            targets[token] = float(pct.replace(",", "."))
    if not targets:
        raise ValueError("no allocation found, e.g. '50% USDT / 30% WHSK'")
    if abs(sum(targets.values()) - 100) > 0.01:
        raise ValueError(f"targets sum to {sum(targets.values())}, must be 100")

    def _num(pattern, default):
        m = re.search(pattern, text, re.IGNORECASE)
        return float(m.group(1).replace(",", ".")) if m else default

    drift = _num(r"meleset\s*(?:>|lebih dari|di atas)?\s*(\d+(?:[.,]\d+)?)\s*%", 5.0)
    drift = _num(r"drift\s*(?:>|above)?\s*(\d+(?:[.,]\d+)?)\s*%", drift)
    max_trade = _num(r"(?:maks|max|per trade)\D{0,20}?(\d+(?:[.,]\d+)?)\s*USDT", 100.0)
    daily_cap = _num(r"(?:per hari|per day|harian)\D{0,20}?(\d+(?:[.,]\d+)?)\s*USDT", 500.0)
    slippage = _num(r"slippage\D{0,20}?(\d+(?:[.,]\d+)?)\s*%", 1.0)

    return {
        "targets_bps": {k: int(v * 100) for k, v in targets.items()},
        "drift_threshold_bps": int(drift * 100),
        "max_trade_usdt": max_trade,
        "daily_cap_usdt": daily_cap,
        "max_slippage_bps": int(slippage * 100),
        "source_text": text.strip(),
    }


def parse_with_gemini(text: str, api_key: str) -> dict:
    """TODO: plug the free Gemini tier here (skill gemini-api-free) for
    policies the rule-based parser cannot understand. Must return the same
    dict shape as parse_policy(), then validate with parse_policy() rules."""
    raise NotImplementedError("Gemini policy parsing not wired yet — use parse_policy()")
