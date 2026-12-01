"""Aegis — chain + contract configuration (HSK Chain).

Mainnet addresses below were taken from prior Horizon participant repos
(Sentinel PHASE_9, Avow, Farol, Breeja) and must be re-verified on the HSK
explorer before any mainnet use. Testnet HSKSwap addresses were verified
1 Dec 2026 (factory getPool read live on-chain; test tokens source-verified
on the testnet explorer). PolicyVault deployed on testnet 1 Dec 2026.
"""

TESTNET = {
    "chain_id": 133,
    "rpc": "https://testnet.hsk.xyz",
    "explorer": "https://testnet-explorer.hskchain.net",
    "faucet": "https://hsk.xyz/faucet",
    # HSKSwap testnet addresses from AceVikings/horizon-hack-flow
    # deployments/133.json (Horizon participant; real swaps 2 Nov 2026).
    # Re-verify on-chain before deploying against them.
    "factory": "0x2dC2c21D1049F786C535bF9d45F999dB5474f3A0",
    "router": "0xa6914E66690c6794244B5f66a09eAEbf66254237",  # SwapRouter02
    "quoter": "0x73820d9eE5Bf1BfcD429580320FC7A374E8fa1cC",
    "position_manager": "0x73dEc6bfa6751509b08480bd97f54b874E3b20e8",
    "tokens": {
        "tUSDT": "0xD57a8171b83E154145f47DcE512786173a9A36ca",  # 6 decimals, mintable test token
        "tWBTC": "0x2C7A171A58AE1690Cf1e01e296aB0CF9Dfc04aA2",  # 8 decimals, mintable test token
        "tWHSK": "0x198c3EC5530463290e2F16988Bf6B8006F4C6995",  # 18 decimals, mintable test token
    },
    "pools": {
        "tWHSK/tUSDT:3000": "0x840fa6e439F52cEa60dABec8BBB820DE80dDb542",
        "tWBTC/tUSDT:3000": "0x9d6A06ae873aD5d34ef13Ac8afE3BA80d1A5eF07",
    },
    # Aegis PolicyVault, deployed 1 Dec 2026 via Remix (deploy tx
    # 0x64373162112a998ab2aaa883d45534f9b2c525882cfc2e3a252ac8ec473b13ba).
    "vault": "0xf56941578014ae225B02844a4214FBc3F704893A",
}

MAINNET = {
    "chain_id": 177,
    "rpc": "https://mainnet.hsk.xyz",
    "explorer": "https://explorer.hskchain.net",
    "router": "0x2c16f75b95Cf1390c328aB70e2CEE7f4b80bD8F3",  # HSKSwap SwapRouter02
    "quoter": "0x603f70466fDdbE3F238220B9a74FFF419a2BbFDD",  # HSKSwap QuoterV2
    "factory": "0x972cA9D1662F5e029cD18327D29026532E84c742",  # HSKSwap V3 Factory
    "tokens": {
        "WHSK": "0xB210D2120d57b758EE163cFfb43e73728c471Cf1",
        "USDT": "0xF1B50eD67A9e2CC94Ad3c477779E2d4cBfFf9029",  # 6 decimals
        "USDCe": "0x054ed45810DbBAb8B27668922D110669c9D88D0a",  # 6 decimals
    },
    # Pools below are PARTIAL (sources truncated them) — verify full address
    # on the explorer before use. Fee 0.30% on all three.
    #   USDT/WHSK pool: 0x4ff515…8905dC
    #   USDT/WETH pool: 0xb92b79…304C16
    #   USDT/WBTC pool: 0xd9EA2c…61449A
    "pools": {},
    # Chainlink feeds (read-only, off-chain seatbelt) — also partial in sources:
    #   ETH/USD: 0xbB091f…5E0242
    #   BTC/USD: 0x204ED5…50360F
    "chainlink": {},
}

NETWORKS = {"testnet": TESTNET, "mainnet": MAINNET}
