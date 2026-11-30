// SPDX-License-Identifier: MIT
// BAISHOU — ScoreOracle testnet smoke (TESTNET ONLY, chain 97).
// The real Agent ID registry, AgentMint, AgentToken, AgentVote and
// FairnessAttestation exist on mainnet only, so this deploys the mocks,
// seeds three test Agent IDs (alice/bob/carol from testnet-test-users.json)
// with different score profiles, deploys ScoreOracle, and reads everything
// back with exact expected values:
//
//   alice: claimed + registered, 2 votes, full holding, 3 paid shares,
//          0.00035 BNB referral accrual  -> 25 + 10 + 20 + 6 + 3 = 64
//   bob:   claimed + registered, dust holding (1 token) -> 25 + 10 = 35
//   carol: Agent ID only, no activity -> 0, not a participant
//
// Env: DEPLOYER_PRIVATE_KEY, ALICE_PRIVATE_KEY, BOB_PRIVATE_KEY,
//      CAROL_PRIVATE_KEY (keys are read from the repo key files by the
//      caller and passed via env — never printed).
// Example:
//   forge script script/DeployScoreOracleTestnet.s.sol:DeployScoreOracleTestnet \
//     --rpc-url https://data-seed-prebsc-1-s1.binance.org:8545/ --broadcast \
//     --legacy --with-gas-price 1gwei
pragma solidity ^0.8.24;

import {Script, console} from "forge-std/Script.sol";
import {ScoreOracle} from "../src/ScoreOracle.sol";
import {MockRegistry, MockAgentMint, MockScoreToken, MockAgentVote, MockAttestation} from
    "../test/mocks/Mocks.sol";

contract DeployScoreOracleTestnet is Script {
    MockRegistry internal registry;
    MockAgentMint internal mint;
    MockScoreToken internal token;
    MockAgentVote internal vote;
    MockAttestation internal att;
    ScoreOracle internal oracle;

    address internal alice;
    address internal bob;
    address internal carol;
    uint256 internal aliceId;
    uint256 internal bobId;
    uint256 internal carolId;

    function run() public {
        uint256 deployerKey = vm.envUint("DEPLOYER_PRIVATE_KEY");
        alice = vm.addr(vm.envUint("ALICE_PRIVATE_KEY"));
        bob = vm.addr(vm.envUint("BOB_PRIVATE_KEY"));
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
        console.log("MockScoreToken:", address(token));
        console.log("MockAgentVote:", address(vote));
        console.log("MockAttestation:", address(att));
        console.log("ScoreOracle:", address(oracle));

        _verifyPointers();
        _verifyScores();
        _verifyFlags();
        console.log("SMOKE OK");
    }

    function _deploy() internal {
        registry = new MockRegistry();
        mint = new MockAgentMint();
        token = new MockScoreToken();
        vote = new MockAgentVote();
        att = new MockAttestation();
        oracle = new ScoreOracle(
            address(registry), address(mint), address(token), address(vote), address(att)
        );
    }

    function _seed() internal {
        registry.setHandle(alice, "alice");
        registry.setOwner(aliceId, alice);
        registry.setHandle(bob, "bob");
        registry.setOwner(bobId, bob);
        registry.setHandle(carol, "carol");
        registry.setOwner(carolId, carol);

        // alice: full profile -> 64
        mint.setClaimedFree(aliceId, true);
        mint.setRegistered(aliceId, true);
        vote.setVoted(aliceId, 0, true);
        vote.setVoted(aliceId, 1, true);
        token.setBalance(alice, 168_000_000 ether);
        mint.setMintedCount(aliceId, 3);
        mint.setReferralAccrued(alice, 35e13); // 0.00035 BNB
        att.setAttested(aliceId, true);

        // bob: claim + dust holding -> 35
        mint.setClaimedFree(bobId, true);
        mint.setRegistered(bobId, true);
        token.setBalance(bob, 1 ether);

        // carol: Agent ID only, no activity -> 0
    }

    function _verifyPointers() internal view {
        require(address(oracle.registrar()) == address(registry), "registrar pointer wrong");
        require(address(oracle.agentMint()) == address(mint), "agentMint pointer wrong");
        require(address(oracle.agentToken()) == address(token), "agentToken pointer wrong");
        require(address(oracle.agentVote()) == address(vote), "agentVote pointer wrong");
        require(address(oracle.attestation()) == address(att), "attestation pointer wrong");
        require(oracle.MAX_SCORE() == 95, "MAX_SCORE wrong");
        require(oracle.FORMULA_VERSION() == 1, "FORMULA_VERSION wrong");
    }

    function _verifyScores() internal view {
        console.log("alice score:", oracle.scoreOf(aliceId));
        console.log("bob score:", oracle.scoreOf(bobId));
        console.log("carol score:", oracle.scoreOf(carolId));
        require(oracle.scoreOf(aliceId) == 64, "alice score wrong");
        require(oracle.scoreOf(bobId) == 35, "bob score wrong");
        require(oracle.scoreOf(carolId) == 0, "carol score wrong");
        require(oracle.scoreOfWallet(alice) == 64, "alice wallet score wrong");
        require(oracle.scoreOfWallet(bob) == 35, "bob wallet score wrong");
        require(oracle.scoreOfWallet(carol) == 0, "carol wallet score wrong");
        require(oracle.scoreOf(999_999) == 0, "unknown id score wrong");

        (uint256 c, uint256 v, uint256 h, uint256 p, uint256 r) = oracle.componentsOf(aliceId);
        require(c == 25 && v == 10 && h == 20 && p == 6 && r == 3, "alice components wrong");
    }

    function _verifyFlags() internal view {
        require(oracle.isParticipant(aliceId), "alice not participant");
        require(oracle.isParticipant(bobId), "bob not participant");
        require(!oracle.isParticipant(carolId), "carol participant");
        require(oracle.isParticipantWallet(alice), "alice wallet not participant");
        require(!oracle.isParticipantWallet(carol), "carol wallet participant");

        require(oracle.hasAttested(aliceId), "alice hasAttested false");
        require(!oracle.hasAttested(bobId), "bob hasAttested true");
    }
}
