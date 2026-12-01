// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @title Aegis PolicyVault
/// @notice Holds funds and enforces the user's rebalancing policy on-chain.
/// The off-chain agent proposes rebalances; the vault enforces caps, the pool
/// allowlist and slippage limits before any swap reaches HSKSwap.
/// @dev HSK Chain Horizon Hackathon Seoul, Track 1 (AI Agent Trading).
/// Built for HSKSwap, a Uniswap V3 fork on HSK Chain (chain 177 / testnet 133).

interface IERC20 {
    function balanceOf(address account) external view returns (uint256);
    function transfer(address to, uint256 amount) external returns (bool);
    function transferFrom(address from, address to, uint256 amount) external returns (bool);
    function approve(address spender, uint256 amount) external returns (bool);
}

interface ISwapRouter02 {
    struct ExactInputSingleParams {
        address tokenIn;
        address tokenOut;
        uint24 fee;
        address recipient;
        uint256 deadline;
        uint256 amountIn;
        uint256 amountOutMinimum;
        uint160 sqrtPriceLimitX96;
    }

    function exactInputSingle(ExactInputSingleParams calldata params)
        external
        payable
        returns (uint256 amountOut);
}

interface IQuoterV2 {
    function quoteExactInputSingle(
        address tokenIn,
        address tokenOut,
        uint24 fee,
        uint256 amountIn,
        uint160 sqrtPriceLimitX96
    )
        external
        returns (
            uint256 amountOut,
            uint160 sqrtPriceX96After,
            uint32 initializedTicksCrossed,
            uint256 gasEstimate
        );
}

contract PolicyVault {
    address public owner;
    address public agent; // off-chain agent allowed to trigger rebalances
    address public immutable router;
    address public immutable quoter;
    bool public active;

    struct Policy {
        address[] assets;
        uint16[] targetBps; // must sum to 10000
        uint16 driftThresholdBps; // rebalance when |actual - target| exceeds this
        uint256 maxTradeAmount; // max amountIn per trade (input-token units)
        uint256 dailyVolumeCap; // max total amountIn per UTC day (input-token units)
        uint16 maxSlippageBps; // <= 1000
    }

    Policy public policy;
    mapping(address => bool) public allowedPools;
    mapping(uint256 => uint256) public volumeByDay; // day number => total amountIn

    event PolicyUpdated(address indexed setter);
    event PoolAllowlisted(address indexed pool, bool allowed);
    event Deposit(address indexed from, address indexed token, uint256 amount);
    event Rebalanced(
        address indexed tokenIn,
        address indexed tokenOut,
        address indexed pool,
        uint256 amountIn,
        uint256 amountOut,
        string reason
    );
    event DecisionLogged(string action, string reason, uint256 timestamp);

    modifier onlyOwner() {
        require(msg.sender == owner, "Aegis: not owner");
        _;
    }

    modifier onlyAgentOrOwner() {
        require(msg.sender == agent || msg.sender == owner, "Aegis: not agent");
        _;
    }

    constructor(address _router, address _quoter, address _agent) {
        require(_router != address(0) && _quoter != address(0), "Aegis: zero address");
        owner = msg.sender;
        router = _router;
        quoter = _quoter;
        agent = _agent;
        active = true;
    }

    function setAgent(address _agent) external onlyOwner {
        require(_agent != address(0), "Aegis: zero address");
        agent = _agent;
    }

    function setActive(bool _active) external onlyOwner {
        active = _active;
    }

    function setPolicy(Policy calldata _policy) external onlyOwner {
        require(_policy.assets.length == _policy.targetBps.length, "Aegis: length mismatch");
        require(_policy.assets.length >= 2, "Aegis: need >= 2 assets");
        uint256 total;
        for (uint256 i; i < _policy.targetBps.length; i++) {
            total += _policy.targetBps[i];
        }
        require(total == 10000, "Aegis: targets must sum to 10000");
        require(_policy.maxSlippageBps <= 1000, "Aegis: slippage too high");
        policy = _policy;
        emit PolicyUpdated(msg.sender);
    }

    /// @notice Read the full policy (the auto-generated `policy()` getter
    /// omits the dynamic arrays, so the agent/dashboard use this instead).
    function getPolicy() external view returns (Policy memory) {
        return policy;
    }

    function setPoolAllowed(address pool, bool allowed) external onlyOwner {
        allowedPools[pool] = allowed;
        emit PoolAllowlisted(pool, allowed);
    }

    function deposit(address token, uint256 amount) external onlyOwner {
        require(
            IERC20(token).transferFrom(msg.sender, address(this), amount),
            "Aegis: deposit failed"
        );
        emit Deposit(msg.sender, token, amount);
    }

    function withdraw(address token, uint256 amount, address to) external onlyOwner {
        require(IERC20(token).transfer(to, amount), "Aegis: withdraw failed");
    }

    /// @notice Quote a swap via HSKSwap QuoterV2. Non-view because QuoterV2 is
    /// non-view upstream; callable off-chain via eth_call and on-chain in txs.
    function quote(address tokenIn, address tokenOut, uint24 fee, uint256 amountIn)
        public
        returns (uint256 amountOut)
    {
        (amountOut, , , ) = IQuoterV2(quoter).quoteExactInputSingle(
            tokenIn,
            tokenOut,
            fee,
            amountIn,
            0
        );
    }

    /// @notice Execute a proposed rebalance after enforcing the policy on-chain.
    function rebalance(
        address tokenIn,
        address tokenOut,
        uint24 fee,
        address pool,
        uint256 amountIn,
        uint256 minOut,
        string calldata reason
    ) external onlyAgentOrOwner returns (uint256 amountOut) {
        require(active, "Aegis: paused");
        require(allowedPools[pool], "Aegis: pool not allowed");
        require(amountIn > 0 && amountIn <= policy.maxTradeAmount, "Aegis: amount over cap");
        uint256 day = block.timestamp / 1 days;
        require(volumeByDay[day] + amountIn <= policy.dailyVolumeCap, "Aegis: daily cap");
        require(
            IERC20(tokenIn).balanceOf(address(this)) >= amountIn,
            "Aegis: insufficient balance"
        );

        uint256 quotedOut = quote(tokenIn, tokenOut, fee, amountIn);
        require(quotedOut >= minOut, "Aegis: quote below minOut");
        uint256 minAllowed = (quotedOut * (10000 - policy.maxSlippageBps)) / 10000;
        require(minOut >= minAllowed, "Aegis: slippage too wide");

        volumeByDay[day] += amountIn;
        require(IERC20(tokenIn).approve(router, amountIn), "Aegis: approve failed");
        amountOut = ISwapRouter02(router).exactInputSingle(
            ISwapRouter02.ExactInputSingleParams({
                tokenIn: tokenIn,
                tokenOut: tokenOut,
                fee: fee,
                recipient: address(this),
                deadline: block.timestamp + 600,
                amountIn: amountIn,
                amountOutMinimum: minOut,
                sqrtPriceLimitX96: 0
            })
        );
        emit Rebalanced(tokenIn, tokenOut, pool, amountIn, amountOut, reason);
        emit DecisionLogged("rebalance", reason, block.timestamp);
    }

    function logDecision(string calldata action, string calldata reason)
        external
        onlyAgentOrOwner
    {
        emit DecisionLogged(action, reason, block.timestamp);
    }
}
