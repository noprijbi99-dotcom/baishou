// SPDX-License-Identifier: MIT
// BAISHOU — ParticipationBadge testnet smoke (TESTNET ONLY, chain 97).
// The real Agent ID registry, AgentMint and ScoreOracle exist on mainnet
// only, so this deploys the mocks, seeds three test Agent IDs
// (alice/bob/carol from testnet-test-users.json) with different score
// profiles, deploys ParticipationBadge (which deploys BadgeToken in its
// constructor), mints from alice (Epic, 65) and bob (Rare, 35), and reads
// everything back with exact expected values:
//
//   alice: claimed, score 65 -> badge #1, Epic, +300,000 BSH
//   bob:   claimed, score 35 -> badge #2, Rare, +300,000 BSH
//   carol: Agent ID only, never claimed -> mint must revert (checked via
//          eth_call after deploy; a reverting broadcast tx would abort
//          the whole forge broadcast)
//
// Env: DEPLOYER_PRIVATE_KEY, ALICE_PRIVATE_KEY, BOB_PRIVATE_KEY,
//      CAROL_PRIVATE_KEY (keys are read from the repo key files by the
//      caller and passed via env — never printed).
// Example:
//   forge script script/DeployBadgeTestnet.s.sol:DeployBadgeTestnet \
//     --rpc-url https://data-seed-prebsc-1-s1.binance.org:8545/ --broadcast \
//     --legacy --with-gas-price 1gwei
pragma solidity ^0.8.24;

import {Script, console} from "forge-std/Script.sol";
import {ParticipationBadge} from "../src/ParticipationBadge.sol";
import {BadgeToken} from "../src/BadgeToken.sol";
import {MockRegistry, MockAgentMint, MockScoreOracle} from "../test/mocks/Mocks.sol";

contract DeployBadgeTestnet is Script {
    MockRegistry internal registry;
    MockAgentMint internal mint;
    MockScoreOracle internal oracle;
    ParticipationBadge internal badge;
    BadgeToken internal token;

    address internal alice;
    address internal bob;
    address internal carol;
    uint256 internal aliceId;
    uint256 internal bobId;
    uint256 internal carolId;

    function run() public {
        uint256 deployerKey = vm.envUint("DEPLOYER_PRIVATE_KEY");
        uint256 aliceKey = vm.envUint("ALICE_PRIVATE_KEY");
        uint256 bobKey = vm.envUint("BOB_PRIVATE_KEY");
        alice = vm.addr(aliceKey);
        bob = vm.addr(bobKey);
        carol = vm.addr(vm.envUint("CAROL_PRIVATE_KEY"));
        aliceId = uint256(keccak256(bytes("alice")));
        bobId = uint256(keccak256(bytes("bob")));
        carolId = uint256(keccak256(bytes("carol")));

        vm.startBroadcast(deployerKey);
        _deploy();
        _seed();
        vm.stopBroadcast();

        console.log("MockRegistry:", address(registry));
        console.log("MockAgentMint:", address(mint));
        console.log("MockScoreOracle:", address(oracle));
        console.log("ParticipationBadge:", address(badge));
        console.log("BadgeToken:", address(token));

        _verifyPointers();

        vm.startBroadcast(aliceKey);
        badge.mint(_solve(alice));
        vm.stopBroadcast();
        vm.startBroadcast(bobKey);
        badge.mint(_solve(bob));
        vm.stopBroadcast();

        _verifyBadges();
        _verifyTokens();
        console.log("SMOKE OK");
    }

    /// @notice Search for a proof-of-work nonce valid for `user`
    ///         (22 leading zero bits on keccak256(user || nonce)).
    ///         Runs locally in the script EVM before broadcasting.
    function _solve(address user) internal view returns (uint256 nonce) {
        uint256 target = uint256(1) << (256 - badge.DIFFICULTY_BITS());
        bytes memory buf = new bytes(52);
        assembly {
            mstore(add(buf, 32), shl(96, user))
        }
        while (true) {
            assembly {
                mstore(add(buf, 52), nonce)
            }
            if (uint256(keccak256(buf)) < target) return nonce;
            nonce++;
        }
    }

    function _deploy() internal {
        registry = new MockRegistry();
        mint = new MockAgentMint();
        oracle = new MockScoreOracle();
        badge = new ParticipationBadge(address(registry), address(mint), address(oracle));
        token = badge.token();
    }

    function _seed() internal {
        registry.setHandle(alice, "alice");
        registry.setOwner(aliceId, alice);
        registry.setHandle(bob, "bob");
        registry.setOwner(bobId, bob);
        registry.setHandle(carol, "carol");
        registry.setOwner(carolId, carol);

        // alice: claimer, score 65 (Epic); bob: claimer, score 35 (Rare);
        // carol: Agent ID only, never claimed.
        mint.setClaimedFree(aliceId, true);
        mint.setClaimedFree(bobId, true);
        oracle.setScore(aliceId, 65);
        oracle.setScore(bobId, 35);
    }

    function _verifyPointers() internal view {
        require(address(badge.registrar()) == address(registry), "registrar pointer wrong");
        require(address(badge.agentMint()) == address(mint), "agentMint pointer wrong");
        require(address(badge.scoreOracle()) == address(oracle), "scoreOracle pointer wrong");
        require(badge.MAX_SUPPLY() == 3333, "MAX_SUPPLY wrong");
        require(badge.totalMinted() == 0, "totalMinted not 0 at deploy");
        require(token.distributor() == address(badge), "distributor wrong");
        require(token.totalSupply() == 1_000_000_000 ether, "supply wrong");
        require(token.balanceOf(address(token)) == 1_000_000_000 ether, "pool wrong");
        require(keccak256(bytes(token.name())) == keccak256(bytes("BAISHOU")), "name wrong");
        require(keccak256(bytes(token.symbol())) == keccak256(bytes("BSH")), "symbol wrong");
    }

    function _verifyBadges() internal view {
        require(badge.totalMinted() == 2, "totalMinted wrong");
        require(badge.ownerOf(1) == alice, "badge 1 owner wrong");
        require(badge.ownerOf(2) == bob, "badge 2 owner wrong");
        require(badge.hasBadge(alice) && badge.hasBadge(bob), "hasBadge wrong");
        require(!badge.hasBadge(carol), "carol hasBadge true");

        (uint256 aId, string memory aHandle, uint8 aScore, ParticipationBadge.Tier aTier,) =
            badge.badgeInfo(1);
        require(aId == aliceId, "alice agentId wrong");
        require(keccak256(bytes(aHandle)) == keccak256(bytes("alice")), "alice handle wrong");
        require(aScore == 65, "alice score wrong");
        require(aTier == ParticipationBadge.Tier.Epic, "alice tier wrong");

        (, , uint8 bScore, ParticipationBadge.Tier bTier,) = badge.badgeInfo(2);
        require(bScore == 35, "bob score wrong");
        require(bTier == ParticipationBadge.Tier.Rare, "bob tier wrong");
    }

    function _verifyTokens() internal view {
        require(token.balanceOf(alice) == 300_000 ether, "alice grant wrong");
        require(token.balanceOf(bob) == 300_000 ether, "bob grant wrong");
        require(token.balanceOf(carol) == 0, "carol balance nonzero");
        require(
            token.balanceOf(address(token)) == 1_000_000_000 ether - 600_000 ether, "pool wrong"
        );
    }
}
