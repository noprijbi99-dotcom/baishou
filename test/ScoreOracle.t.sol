// SPDX-License-Identifier: MIT
// BAISHOU — ScoreOracle tests.
// Formula v1 on-chain (max 95; tenure excluded, see src/ScoreOracle.sol):
//   claim 25 · votes 5/question max 20 · holding 10 / 20 at full allocation
//   paid 2/share max 20 · referral 1 per 0.0001 BNB max 10.
pragma solidity ^0.8.24;

import {Test} from "forge-std/Test.sol";
import {ScoreOracle} from "../src/ScoreOracle.sol";
import {MockRegistry, MockAgentMint, MockScoreToken, MockAgentVote, MockAttestation} from
    "./mocks/Mocks.sol";

/// @notice Registry whose ownerOf reverts for unknown tokens (like a real
///         ERC-721), to exercise ScoreOracle.walletOf's catch path.
contract RevertingRegistry {
    mapping(address => string) private _handles;
    mapping(uint256 => address) private _owners;

    function setHandle(address user, string calldata handle) external {
        _handles[user] = handle;
    }

    function setOwner(uint256 id, address user) external {
        _owners[id] = user;
    }

    function handleOf(address user) external view returns (string memory) {
        return _handles[user];
    }

    function ownerOf(uint256 id) external view returns (address) {
        address owner = _owners[id];
        require(owner != address(0), "nonexistent token");
        return owner;
    }
}

contract ScoreOracleTest is Test {
    ScoreOracle internal oracle;
    MockRegistry internal registry;
    MockAgentMint internal mint;
    MockScoreToken internal token;
    MockAgentVote internal vote;
    MockAttestation internal att;

    address internal alice = makeAddr("alice");
    address internal bob = makeAddr("bob");
    address internal carol = makeAddr("carol");
    address internal stranger = makeAddr("stranger");

    uint256 internal constant ALICE_ID = uint256(keccak256(bytes("alice")));
    uint256 internal constant BOB_ID = uint256(keccak256(bytes("bob")));
    uint256 internal constant CAROL_ID = uint256(keccak256(bytes("carol")));

    uint256 internal constant FULL = 168_000_000 ether;

    function setUp() public {
        registry = new MockRegistry();
        mint = new MockAgentMint();
        token = new MockScoreToken();
        vote = new MockAgentVote();
        att = new MockAttestation();
        oracle = new ScoreOracle(
            address(registry), address(mint), address(token), address(vote), address(att)
        );

        registry.setHandle(alice, "alice");
        registry.setOwner(ALICE_ID, alice);
        registry.setHandle(bob, "bob");
        registry.setOwner(BOB_ID, bob);
        registry.setHandle(carol, "carol");
        registry.setOwner(CAROL_ID, carol);
    }

    // ---------- wiring ----------

    function test_constructorPointers() public view {
        assertEq(address(oracle.registrar()), address(registry));
        assertEq(address(oracle.agentMint()), address(mint));
        assertEq(address(oracle.agentToken()), address(token));
        assertEq(address(oracle.agentVote()), address(vote));
        assertEq(address(oracle.attestation()), address(att));
        assertEq(oracle.FORMULA_VERSION(), 1);
        assertEq(oracle.MAX_SCORE(), 95);
        assertEq(oracle.FULL_HOLDING(), FULL);
        assertEq(oracle.REFERRAL_WEI_PER_POINT(), 1e14);
    }

    function test_agentIdOf() public view {
        (uint256 id, bool ok) = oracle.agentIdOf(alice);
        assertEq(id, ALICE_ID);
        assertTrue(ok);
        (, ok) = oracle.agentIdOf(stranger);
        assertFalse(ok);
        assertEq(oracle.walletOf(ALICE_ID), alice);
        assertEq(oracle.walletOf(999_999), address(0));
    }

    // ---------- zero / non-participant ----------

    function test_unknownIdScoresZero() public view {
        assertEq(oracle.scoreOf(999_999), 0);
        assertFalse(oracle.isParticipant(999_999));
        assertFalse(oracle.hasAttested(999_999));
        (uint256 c, uint256 v, uint256 h, uint256 p, uint256 r) = oracle.componentsOf(999_999);
        assertEq(c + v + h + p + r, 0);
    }

    function test_holderWithNoActivityScoresZero() public view {
        // Carol holds an Agent ID but never claimed, voted or minted.
        assertEq(oracle.scoreOf(CAROL_ID), 0);
        assertEq(oracle.scoreOfWallet(carol), 0);
        assertFalse(oracle.isParticipant(CAROL_ID));
        assertFalse(oracle.isParticipantWallet(carol));
    }

    function test_walletWithoutAgentIdScoresZero() public view {
        assertEq(oracle.scoreOfWallet(stranger), 0);
        assertFalse(oracle.isParticipantWallet(stranger));
    }

    // ---------- components ----------

    function test_claimComponent() public {
        mint.setClaimedFree(ALICE_ID, true);
        (uint256 c,,,,) = oracle.componentsOf(ALICE_ID);
        assertEq(c, 25);
        assertEq(oracle.scoreOf(ALICE_ID), 25);
    }

    function test_votesComponent() public {
        vote.setVoted(ALICE_ID, 0, true);
        (, uint256 v,,,) = oracle.componentsOf(ALICE_ID);
        assertEq(v, 5);

        vote.setVoted(ALICE_ID, 1, true);
        vote.setVoted(ALICE_ID, 3, true);
        (, v,,,) = oracle.componentsOf(ALICE_ID);
        assertEq(v, 15);

        vote.setVoted(ALICE_ID, 2, true);
        (, v,,,) = oracle.componentsOf(ALICE_ID);
        assertEq(v, 20); // all 4 questions = max
    }

    function test_holdingComponent() public {
        token.setBalance(alice, 1);
        (,, uint256 h,,) = oracle.componentsOf(ALICE_ID);
        assertEq(h, 10);

        token.setBalance(alice, FULL - 1);
        (,, h,,) = oracle.componentsOf(ALICE_ID);
        assertEq(h, 10);

        token.setBalance(alice, FULL);
        (,, h,,) = oracle.componentsOf(ALICE_ID);
        assertEq(h, 20);

        token.setBalance(alice, FULL * 3);
        (,, h,,) = oracle.componentsOf(ALICE_ID);
        assertEq(h, 20); // capped at full-allocation tier
    }

    function test_paidComponentAndCap() public {
        mint.setMintedCount(ALICE_ID, 3);
        (,,, uint256 p,) = oracle.componentsOf(ALICE_ID);
        assertEq(p, 6);

        mint.setMintedCount(ALICE_ID, 10);
        (,,, p,) = oracle.componentsOf(ALICE_ID);
        assertEq(p, 20);

        mint.setMintedCount(ALICE_ID, 500);
        (,,, p,) = oracle.componentsOf(ALICE_ID);
        assertEq(p, 20); // capped
    }

    function test_referralComponentAndCap() public {
        // Below one point: 0.00005 BNB.
        mint.setReferralAccrued(alice, 5e13);
        (,,,, uint256 r) = oracle.componentsOf(ALICE_ID);
        assertEq(r, 0);

        // Exactly 0.0001 BNB = 1 point.
        mint.setReferralAccrued(alice, 1e14);
        (,,,, r) = oracle.componentsOf(ALICE_ID);
        assertEq(r, 1);

        // 0.00035 BNB = 3 points (floor).
        mint.setReferralAccrued(alice, 35e13);
        (,,,, r) = oracle.componentsOf(ALICE_ID);
        assertEq(r, 3);

        // 0.005 BNB = 50 raw points, capped at 10.
        mint.setReferralAccrued(alice, 5e15);
        (,,,, r) = oracle.componentsOf(ALICE_ID);
        assertEq(r, 10);
    }

    function test_referralIsWalletKeyedNotTokenKeyed() public {
        // Referral accrual belongs to the wallet: bob's accrual must not
        // leak into alice's score.
        mint.setReferralAccrued(bob, 1e15);
        (,,,, uint256 rAlice) = oracle.componentsOf(ALICE_ID);
        (,,,, uint256 rBob) = oracle.componentsOf(BOB_ID);
        assertEq(rAlice, 0);
        assertEq(rBob, 10);
    }

    // ---------- combined scores ----------

    function test_maxScore95() public {
        mint.setClaimedFree(ALICE_ID, true);
        for (uint256 q = 0; q < 4; q++) vote.setVoted(ALICE_ID, q, true);
        token.setBalance(alice, FULL);
        mint.setMintedCount(ALICE_ID, 10);
        mint.setReferralAccrued(alice, 1e15);
        assertEq(oracle.scoreOf(ALICE_ID), 95);
        assertEq(oracle.scoreOf(ALICE_ID), oracle.MAX_SCORE());
    }

    function test_nosaLikeProfile() public {
        // Mirrors nosa.ai at deploy time: claimed, 1 vote, full holding,
        // no paid mints, no referral accrual -> 25 + 5 + 20 = 50.
        mint.setClaimedFree(ALICE_ID, true);
        vote.setVoted(ALICE_ID, 0, true);
        token.setBalance(alice, FULL);
        assertEq(oracle.scoreOf(ALICE_ID), 50);
        assertEq(oracle.scoreOfWallet(alice), 50);
    }

    function test_scoreOfWalletMatchesScoreOf() public {
        mint.setClaimedFree(BOB_ID, true);
        vote.setVoted(BOB_ID, 2, true);
        token.setBalance(bob, 123 ether);
        mint.setMintedCount(BOB_ID, 4);
        mint.setReferralAccrued(bob, 2e14);
        // 25 + 5 + 10 + 8 + 2 = 50
        assertEq(oracle.scoreOf(BOB_ID), 50);
        assertEq(oracle.scoreOfWallet(bob), oracle.scoreOf(BOB_ID));
    }

    // ---------- participant + attestation passthroughs ----------

    function test_isParticipantPassthrough() public {
        assertFalse(oracle.isParticipant(ALICE_ID));
        mint.setRegistered(ALICE_ID, true);
        assertTrue(oracle.isParticipant(ALICE_ID));
        assertTrue(oracle.isParticipantWallet(alice));
        assertFalse(oracle.isParticipantWallet(stranger));
    }

    function test_hasAttestedPassthrough() public {
        assertFalse(oracle.hasAttested(ALICE_ID));
        att.setAttested(ALICE_ID, true);
        assertTrue(oracle.hasAttested(ALICE_ID));
        assertFalse(oracle.hasAttested(BOB_ID));
    }

    // ---------- wallet resolution edge cases ----------

    function test_scoreFollowsCurrentWallet() public {
        // Alice's Agent ID moves to bob's wallet: holding/referral now read
        // bob's balances, tokenId-keyed components stay with the ID.
        mint.setClaimedFree(ALICE_ID, true);
        token.setBalance(alice, FULL);
        assertEq(oracle.scoreOf(ALICE_ID), 45);

        registry.setOwner(ALICE_ID, bob);
        assertEq(oracle.scoreOf(ALICE_ID), 25); // bob holds nothing yet

        token.setBalance(bob, 1);
        assertEq(oracle.scoreOf(ALICE_ID), 35);
    }

    function test_revertingOwnerOfScoresTokenKeyedOnly() public {
        // With an ERC-721-style registry, ownerOf reverts for unknown IDs;
        // scoreOf must still answer (wallet = address(0), holding/referral 0).
        RevertingRegistry strict = new RevertingRegistry();
        ScoreOracle strictOracle = new ScoreOracle(
            address(strict), address(mint), address(token), address(vote), address(att)
        );
        strict.setHandle(alice, "alice");
        strict.setOwner(ALICE_ID, alice);

        assertEq(strictOracle.walletOf(424_242), address(0));
        assertEq(strictOracle.scoreOf(424_242), 0);

        mint.setClaimedFree(ALICE_ID, true);
        token.setBalance(alice, FULL);
        assertEq(strictOracle.scoreOf(ALICE_ID), 45);
        assertEq(strictOracle.scoreOfWallet(alice), 45);
        assertEq(strictOracle.scoreOfWallet(stranger), 0);
    }
}
