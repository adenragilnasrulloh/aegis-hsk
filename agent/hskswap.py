"""Aegis — read-only HSKSwap / token helpers (web3.py).

Only reads chain state. Nothing here signs or broadcasts.
"""

from web3 import Web3

ERC20_ABI = [
    {"constant": True, "inputs": [{"name": "a", "type": "address"}], "name": "balanceOf",
     "outputs": [{"name": "", "type": "uint256"}], "type": "function"},
    {"constant": True, "inputs": [], "name": "decimals",
     "outputs": [{"name": "", "type": "uint8"}], "type": "function"},
    {"constant": True, "inputs": [], "name": "symbol",
     "outputs": [{"name": "", "type": "string"}], "type": "function"},
]

POOL_ABI = [
    {"constant": True, "inputs": [], "name": "slot0",
     "outputs": [{"name": "sqrtPriceX96", "type": "uint160"},
                 {"name": "tick", "type": "int24"},
                 {"name": "observationIndex", "type": "uint16"},
                 {"name": "observationCardinality", "type": "uint16"},
                 {"name": "observationCardinalityNext", "type": "uint16"},
                 {"name": "feeProtocol", "type": "uint8"},
                 {"name": "unlocked", "type": "bool"}], "type": "function"},
]

QUOTER_ABI = [
    {"constant": False, "inputs": [{"name": "tokenIn", "type": "address"},
                                   {"name": "tokenOut", "type": "address"},
                                   {"name": "fee", "type": "uint24"},
                                   {"name": "amountIn", "type": "uint256"},
                                   {"name": "sqrtPriceLimitX96", "type": "uint160"}],
     "name": "quoteExactInputSingle",
     "outputs": [{"name": "amountOut", "type": "uint256"},
                 {"name": "sqrtPriceX96After", "type": "uint160"},
                 {"name": "initializedTicksCrossed", "type": "uint32"},
                 {"name": "gasEstimate", "type": "uint256"}], "type": "function"},
]


def connect(rpc_url: str) -> Web3:
    w3 = Web3(Web3.HTTPProvider(rpc_url, request_kwargs={"timeout": 20}))
    if not w3.is_connected():
        raise ConnectionError(f"cannot reach RPC {rpc_url}")
    return w3


def token_balance(w3: Web3, token: str, holder: str) -> int:
    return w3.eth.contract(address=token, abi=ERC20_ABI).functions.balanceOf(holder).call()


def token_decimals(w3: Web3, token: str) -> int:
    return w3.eth.contract(address=token, abi=ERC20_ABI).functions.decimals().call()


def pool_price_x96(w3: Web3, pool: str) -> int:
    """sqrtPriceX96 from slot0. Price token1/token0 = (sqrtPriceX96 / 2**96) ** 2."""
    return w3.eth.contract(address=pool, abi=POOL_ABI).functions.slot0().call()[0]


def price_from_sqrt(sqrt_price_x96: int, dec0: int, dec1: int) -> float:
    """Price of token1 in units of token0, adjusted for decimals."""
    ratio = (sqrt_price_x96 / 2**96) ** 2
    return ratio * (10 ** (dec0 - dec1))


def quote(w3: Web3, quoter: str, token_in: str, token_out: str, fee: int, amount_in: int) -> int:
    out = w3.eth.contract(address=quoter, abi=QUOTER_ABI).functions.quoteExactInputSingle(
        token_in, token_out, fee, amount_in, 0
    ).call()
    return out[0]
