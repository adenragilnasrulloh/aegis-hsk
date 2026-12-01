"""Aegis agent — one rebalancing check.

Default mode is DRY-RUN: reads the chain, computes allocation drift, prints
the rebalance plan, writes status.json for the dashboard. It NEVER broadcasts.

With --execute it calls PolicyVault.rebalance() with the agent key. That is a
real transaction: only run it on testnet, with test funds, after Eaglee's
explicit approval for that session.

Usage:
  python agent.py --network testnet --policy "Jaga 50% USDT / 30% WHSK / 20% WBTC, ..."
  python agent.py --network testnet --execute   # needs VAULT_ADDRESS + AGENT_KEY in .env
"""

import argparse
import json
import os
import sys

from dotenv import load_dotenv

sys.path.insert(0, os.path.dirname(__file__))
from config import NETWORKS  # noqa: E402
from hskswap import connect, token_balance, token_decimals  # noqa: E402
from policy import parse_policy  # noqa: E402

DEFAULT_POLICY = (
    "Jaga 50% USDT / 30% WHSK / 20% WBTC, rebalance kalau meleset >5%, "
    "maks 100 USDT per trade, maks 500 USDT per hari, slippage maks 1%"
)

VAULT_ABI = [
    {"constant": False, "inputs": [{"name": "tokenIn", "type": "address"},
                                   {"name": "tokenOut", "type": "address"},
                                   {"name": "fee", "type": "uint24"},
                                   {"name": "pool", "type": "address"},
                                   {"name": "amountIn", "type": "uint256"},
                                   {"name": "minOut", "type": "uint256"},
                                   {"name": "reason", "type": "string"}],
     "name": "rebalance", "outputs": [{"name": "amountOut", "type": "uint256"}],
     "type": "function"},
]


def main() -> None:
    load_dotenv()
    ap = argparse.ArgumentParser()
    ap.add_argument("--network", default="testnet", choices=list(NETWORKS))
    ap.add_argument("--policy", default=DEFAULT_POLICY)
    ap.add_argument("--execute", action="store_true",
                    help="broadcast rebalance tx (needs VAULT_ADDRESS + AGENT_KEY)")
    args = ap.parse_args()

    net = NETWORKS[args.network]
    policy = parse_policy(args.policy)
    print(f"Policy: {policy['targets_bps']} drift>{policy['drift_threshold_bps']}bps")

    w3 = connect(net["rpc"])
    print(f"Connected: chain {w3.eth.chain_id} block {w3.eth.block_number}")

    vault = os.environ.get("VAULT_ADDRESS")
    status = {"network": args.network, "policy": policy, "allocations": {}, "plan": None}
    if not vault:
        print("No VAULT_ADDRESS set — dry-run stops after policy parse (nothing to read).")
        print("Set VAULT_ADDRESS in agent/.env once the vault is deployed on testnet.")
        _write_status(status)
        return

    tokens = net["tokens"]
    prices = {"USDT": 1.0, "USDCe": 1.0}  # stablecoins at par for v1; WHSK/WBTC priced via pool later
    total_usd = 0.0
    for symbol, target_bps in policy["targets_bps"].items():
        addr = tokens.get(symbol)
        if not addr:
            print(f"  {symbol}: no token address on {args.network} — skipped")
            continue
        dec = token_decimals(w3, addr)
        bal = token_balance(w3, addr, vault) / 10**dec
        usd = bal * prices.get(symbol, 0.0)  # WHSK/WBTC need pool price — TODO
        total_usd += usd
        status["allocations"][symbol] = {"balance": bal, "usd": usd, "target_bps": target_bps}
        print(f"  {symbol}: {bal:.4f} (~${usd:.2f}) target {target_bps/100:.0f}%")

    if total_usd <= 0:
        print("Vault holds no priced assets yet — nothing to rebalance.")
        _write_status(status)
        return

    worst = None
    for symbol, a in status["allocations"].items():
        actual_bps = int(a["usd"] / total_usd * 10000)
        drift = actual_bps - a["target_bps"]
        a["actual_bps"] = actual_bps
        a["drift_bps"] = drift
        if worst is None or abs(drift) > abs(worst[1]):
            worst = (symbol, drift)
    print(f"Total ~${total_usd:.2f}; worst drift: {worst[0]} {worst[1]/100:+.2f}%")
    if abs(worst[1]) <= policy["drift_threshold_bps"]:
        print("Within threshold — no rebalance.")
        _write_status(status)
        return

    plan = {"action": "rebalance", "asset": worst[0], "drift_bps": worst[1],
            "note": "trade sizing + pool price check TODO (needs verified testnet pools)"}
    status["plan"] = plan
    print(f"PLAN: {plan}")
    if not args.execute:
        print("Dry-run only — no transaction sent. Re-run with --execute to broadcast.")
        _write_status(status)
        return

    key = os.environ.get("AGENT_KEY")
    if not key:
        raise SystemExit("AGENT_KEY missing in .env — refusing to execute.")
    print("EXECUTE mode is scaffolded but the on-chain call is intentionally not "
          "wired until testnet pool addresses are verified. Refusing to broadcast.")
    _write_status(status)


def _write_status(status: dict) -> None:
    path = os.path.join(os.path.dirname(__file__), "status.json")
    with open(path, "w") as f:
        json.dump(status, f, indent=2)
    print(f"status.json written to {path}")


if __name__ == "__main__":
    main()
