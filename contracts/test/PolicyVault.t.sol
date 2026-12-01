// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "forge-std/Test.sol";
import "../src/PolicyVault.sol";

contract MockERC20 is IERC20 {
    mapping(address => uint256) public balances;
    mapping(address => mapping(address => uint256)) public allowances;

    function mint(address to, uint256 amount) external {
        balances[to] += amount;
    }

    function balanceOf(address account) external view returns (uint256) {
        return balances[account];
    }

    function transfer(address to, uint256 amount) external returns (bool) {
        require(balances[msg.sender] >= amount, "mock: insufficient");
        balances[msg.sender] -= amount;
        balances[to] += amount;
        return true;
    }

    function transferFrom(address from, address to, uint256 amount) external returns (bool) {
        require(balances[from] >= amount, "mock: insufficient");
        require(allowances[from][msg.sender] >= amount, "mock: no allowance");
        allowances[from][msg.sender] -= amount;
        balances[from] -= amount;
        balances[to] += amount;
        return true;
    }

    function approve(address spender, uint256 amount) external returns (bool) {
        allowances[msg.sender][spender] = amount;
        return true;
    }
}

contract MockRouter {
    uint256 public outAmount;

    function setOut(uint256 o) external {
        outAmount = o;
    }

    function exactInputSingle(ISwapRouter02.ExactInputSingleParams calldata)
        external
        payable
        returns (uint256)
    {
        return outAmount;
    }
}

contract MockQuoter {
    uint256 public quoteOut;

    function setQuote(uint256 q) external {
        quoteOut = q;
    }

    function quoteExactInputSingle(address, address, uint24, uint256, uint160)
        external
        returns (uint256, uint160, uint32, uint256)
    {
        return (quoteOut, 0, 0, 0);
    }
}

contract PolicyVaultTest is Test {
    PolicyVault vault;
    MockERC20 usdt;
    MockERC20 whsk;
    MockRouter router;
    MockQuoter quoter;
    address owner = address(this);
    address agent = address(0xA9E77);
    address attacker = address(0xBEEF);

    function setUp() public {
        usdt = new MockERC20();
        whsk = new MockERC20();
        router = new MockRouter();
        quoter = new MockQuoter();
        vault = new PolicyVault(address(router), address(quoter), agent);
        usdt.mint(address(vault), 1_000_000e6);
        router.setOut(990e6);
        quoter.setQuote(1000e6);
    }

    function _policy() internal view returns (PolicyVault.Policy memory) {
        address[] memory assets = new address[](2);
        assets[0] = address(usdt);
        assets[1] = address(whsk);
        uint16[] memory targets = new uint16[](2);
        targets[0] = 5000;
        targets[1] = 5000;
        return
            PolicyVault.Policy({
                assets: assets,
                targetBps: targets,
                driftThresholdBps: 500,
                maxTradeAmount: 100e6,
                dailyVolumeCap: 500e6,
                maxSlippageBps: 100
            });
    }

    function testSetPolicy() public {
        vault.setPolicy(_policy());
        PolicyVault.Policy memory p = vault.getPolicy();
        assertEq(p.maxTradeAmount, 100e6);
        assertEq(p.targetBps[0], 5000);
    }

    function testNonOwnerCannotSetPolicy() public {
        vm.prank(attacker);
        vm.expectRevert("Aegis: not owner");
        vault.setPolicy(_policy());
    }

    function testTargetsMustSumTo10000() public {
        PolicyVault.Policy memory p = _policy();
        p.targetBps[0] = 4000;
        vm.expectRevert("Aegis: targets must sum to 10000");
        vault.setPolicy(p);
    }

    function testRebalanceOverCapReverts() public {
        vault.setPolicy(_policy());
        address pool = address(0x1234);
        vault.setPoolAllowed(pool, true);
        vm.prank(agent);
        vm.expectRevert("Aegis: amount over cap");
        vault.rebalance(address(usdt), address(whsk), 3000, pool, 101e6, 90e6, "drift");
    }

    function testRebalanceDisallowedPoolReverts() public {
        vault.setPolicy(_policy());
        vm.prank(agent);
        vm.expectRevert("Aegis: pool not allowed");
        vault.rebalance(address(usdt), address(whsk), 3000, address(0x1234), 50e6, 45e6, "drift");
    }

    function testRebalanceHappyPath() public {
        vault.setPolicy(_policy());
        address pool = address(0x1234);
        vault.setPoolAllowed(pool, true);
        vm.prank(agent);
        uint256 out = vault.rebalance(
            address(usdt),
            address(whsk),
            3000,
            pool,
            50e6,
            990e6,
            "USDT 55% vs target 50%"
        );
        assertEq(out, 990e6);
        assertEq(vault.volumeByDay(block.timestamp / 1 days), 50e6);
    }
}
