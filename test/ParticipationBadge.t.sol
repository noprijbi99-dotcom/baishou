// SPDX-License-Identifier: MIT
// BAISHOU — ParticipationBadge tests.
// Eligibility mirrors production: Agent ID resolution is AgentMint._agent()
// (id = keccak256(handle), ok = ownerOf(id) == user) and the claim check is
// AgentMint.claimedFree(id), mocked here with MockAgentMint. The score
// snapshot comes from ScoreOracle.scoreOf(id), mocked with MockScoreOracle.
// Every mint also needs a proof-of-work nonce (22 leading zero bits on
// keccak256(abi.encodePacked(minter, nonce))); the _solve helper below
// searches for one, starting from precomputed hints so the suite stays
// fast. One puzzle test performs a genuine from-zero search.
pragma solidity ^0.8.24;

import {Test} from "forge-std/Test.sol";
import {ParticipationBadge} from "../src/ParticipationBadge.sol";
import {BadgeToken} from "../src/BadgeToken.sol";
import {MockRegistry, MockAgentMint, MockScoreOracle} from "./mocks/Mocks.sol";

/// @notice Minimal ERC-721 receiver for safeTransferFrom tests.
contract GoodReceiver {
    function onERC721Received(address, address, uint256, bytes calldata)
        external
        pure
        returns (bytes4)
    {
        return 0x150b7a02;
    }
}

/// @notice Receiver that rejects tokens (wrong magic value).
contract BadReceiver {
    function onERC721Received(address, address, uint256, bytes calldata)
        external
        pure
        returns (bytes4)
    {
        return 0xdeadbeef;
    }
}

contract ParticipationBadgeTest is Test {
    ParticipationBadge internal badge;
    BadgeToken internal token;
    MockRegistry internal registry;
    MockAgentMint internal mint;
    MockScoreOracle internal oracle;

    address internal alice = makeAddr("alice");
    address internal bob = makeAddr("bob");
    address internal carol = makeAddr("carol");
    address internal dave = makeAddr("dave");
    address internal stranger = makeAddr("stranger");

    uint256 internal constant ALICE_ID = uint256(keccak256(bytes("alice")));
    uint256 internal constant BOB_ID = uint256(keccak256(bytes("bob")));
    uint256 internal constant CAROL_ID = uint256(keccak256(bytes("carol")));

    function setUp() public {
        registry = new MockRegistry();
        mint = new MockAgentMint();
        oracle = new MockScoreOracle();
        badge = new ParticipationBadge(address(registry), address(mint), address(oracle));
        token = badge.token();

        registry.setHandle(alice, "alice");
        registry.setOwner(ALICE_ID, alice);
        registry.setHandle(bob, "bob");
        registry.setOwner(BOB_ID, bob);
        registry.setHandle(carol, "carol");
        registry.setOwner(CAROL_ID, carol);

        // Alice and Bob claimed the free allocation; Carol did not.
        mint.setClaimedFree(ALICE_ID, true);
        mint.setClaimedFree(BOB_ID, true);

        oracle.setScore(ALICE_ID, 65); // Epic
        oracle.setScore(BOB_ID, 35); // Rare

        // Precomputed valid puzzle nonces (first solution per wallet,
        // found by an offline search; _solve verifies from the hint).
        _hints[alice] = 16080020;
        _hints[bob] = 541175;
        _hints[carol] = 2862771;
        _hints[dave] = 3226883;
        _hints[stranger] = 4675930;

        vm.warp(1_800_000_000);
    }

    // ---------- proof-of-work helpers ----------

    uint256 internal constant PUZZLE_BITS = 22; // mirrors badge.DIFFICULTY_BITS()

    mapping(address => uint256) internal _hints;

    // First valid nonce for makeAddr("claimer" ++ i), i = 0..19, matching
    // the loop in test_grantInvariantAcrossManyMints.
    uint256[20] internal claimerHints = [
        764018,
        950905,
        4446081,
        1292366,
        2676390,
        3199924,
        7348162,
        1242224,
        2858794,
        4763808,
        1557135,
        2326954,
        7976755,
        896488,
        1091459,
        3623582,
        4104921,
        1023679,
        1015658,
        11739698
    ];

    /// @notice Search upward from the precomputed hint until a valid
    ///         nonce for `user` is found. Pure local computation (no
    ///         external calls), so it is safe between vm.prank and mint.
    function _solve(address user) internal view returns (uint256) {
        return _search(user, _hints[user]);
    }

    /// @notice Genuine from-zero search (used by the puzzle test).
    function _solveFromZero(address user) internal pure returns (uint256) {
        return _search(user, 0);
    }

    function _search(address user, uint256 start) internal pure returns (uint256 nonce) {
        uint256 target = uint256(1) << (256 - PUZZLE_BITS);
        bytes memory buf = new bytes(52);
        assembly {
            mstore(add(buf, 32), shl(96, user))
        }
        nonce = start;
        while (true) {
            assembly {
                mstore(add(buf, 52), nonce)
            }
            if (uint256(keccak256(buf)) < target) return nonce;
            nonce++;
        }
    }

    /// @notice First nonce (from 0) that is NOT a valid solution.
    function _invalidNonce(address user) internal pure returns (uint256 nonce) {
        uint256 target = uint256(1) << (256 - PUZZLE_BITS);
        bytes memory buf = new bytes(52);
        assembly {
            mstore(add(buf, 32), shl(96, user))
        }
        while (true) {
            assembly {
                mstore(add(buf, 52), nonce)
            }
            if (uint256(keccak256(buf)) >= target) return nonce;
            nonce++;
        }
    }

    // ---------- wiring ----------

    function test_constructorPointers() public view {
        assertEq(address(badge.registrar()), address(registry));
        assertEq(address(badge.agentMint()), address(mint));
        assertEq(address(badge.scoreOracle()), address(oracle));
        assertEq(badge.totalMinted(), 0);
        assertEq(badge.MAX_SUPPLY(), 3333);
        assertEq(badge.name(), "BAISHOU Participation Badge");
        assertEq(badge.symbol(), "BAISHOU-BADGE");
    }

    function test_constructorRejectsZeroAddress() public {
        vm.expectRevert(ParticipationBadge.ZeroAddress.selector);
        new ParticipationBadge(address(0), address(mint), address(oracle));
        vm.expectRevert(ParticipationBadge.ZeroAddress.selector);
        new ParticipationBadge(address(registry), address(0), address(oracle));
        vm.expectRevert(ParticipationBadge.ZeroAddress.selector);
        new ParticipationBadge(address(registry), address(mint), address(0));
    }

    function test_supportsInterface() public view {
        assertTrue(badge.supportsInterface(0x01ffc9a7)); // ERC-165
        assertTrue(badge.supportsInterface(0x80ac58cd)); // ERC-721
        assertTrue(badge.supportsInterface(0x5b5e139f)); // ERC-721 Metadata
        assertFalse(badge.supportsInterface(0xffffffff));
    }

    // ---------- eligibility ----------

    function test_nonHolderReverts() public {
        vm.prank(stranger);
        vm.expectRevert(ParticipationBadge.NotAgentIdHolder.selector);
        badge.mint(_solve(stranger));
    }

    function test_handleWithoutOwnershipReverts() public {
        registry.setHandle(dave, "alice"); // ALICE_ID is owned by alice
        vm.prank(dave);
        vm.expectRevert(ParticipationBadge.NotAgentIdHolder.selector);
        badge.mint(_solve(dave));
    }

    function test_holderWhoNeverClaimedReverts() public {
        vm.prank(carol);
        vm.expectRevert(ParticipationBadge.NotFreeClaimer.selector);
        badge.mint(_solve(carol));
        assertEq(badge.totalMinted(), 0);
        assertFalse(badge.hasBadge(carol));
    }

    // ---------- proof of work ----------

    function test_puzzleDifficultyConstant() public view {
        assertEq(badge.DIFFICULTY_BITS(), 22);
        assertEq(PUZZLE_BITS, badge.DIFFICULTY_BITS());
    }

    function test_puzzleValidNonceMints() public {
        // Genuine from-zero search in-test (no hint). Bob's first
        // solution is early (541,175), keeping this test fast.
        uint256 nonce = _solveFromZero(bob);
        assertTrue(badge.isValidSolution(bob, nonce));
        vm.prank(bob);
        uint256 badgeId = badge.mint(nonce);
        assertEq(badgeId, 1);
        assertEq(badge.ownerOf(1), bob);
        assertEq(token.balanceOf(bob), 300_000 ether);
    }

    function test_puzzleInvalidNonceReverts() public {
        uint256 bad = _invalidNonce(alice);
        assertFalse(badge.isValidSolution(alice, bad));
        vm.prank(alice);
        vm.expectRevert(ParticipationBadge.InvalidPuzzleSolution.selector);
        badge.mint(bad);
        assertEq(badge.totalMinted(), 0);
        assertEq(token.balanceOf(alice), 0);
        // The failed attempt does not consume the allowance.
        vm.prank(alice);
        badge.mint(_solve(alice));
        assertEq(badge.totalMinted(), 1);
    }

    function test_puzzleNonceBoundToWallet() public {
        uint256 aliceNonce = _solve(alice);
        assertTrue(badge.isValidSolution(alice, aliceNonce));
        // Alice's solution must not validate for Bob; if it ever did,
        // take Alice's next solution instead.
        while (badge.isValidSolution(bob, aliceNonce)) {
            aliceNonce = _search(alice, aliceNonce + 1);
        }
        assertFalse(badge.isValidSolution(bob, aliceNonce));
        vm.prank(bob);
        vm.expectRevert(ParticipationBadge.InvalidPuzzleSolution.selector);
        badge.mint(aliceNonce);
        // Bob's own solution works.
        vm.prank(bob);
        badge.mint(_solve(bob));
        assertEq(badge.totalMinted(), 1);
        assertEq(badge.ownerOf(1), bob);
    }

    function test_isValidSolutionHelper() public view {
        assertTrue(badge.isValidSolution(alice, _solve(alice)));
        assertTrue(badge.isValidSolution(bob, _solve(bob)));
        assertFalse(badge.isValidSolution(alice, _invalidNonce(alice)));
        assertFalse(badge.isValidSolution(bob, _invalidNonce(bob)));
    }

    // ---------- minting ----------

    function test_claimerMintsOnce() public {
        vm.expectEmit(true, true, true, true);
        emit ParticipationBadge.BadgeMinted(1, alice, ALICE_ID, 65, ParticipationBadge.Tier.Epic);
        vm.prank(alice);
        uint256 badgeId = badge.mint(_solve(alice));

        assertEq(badgeId, 1);
        assertEq(badge.totalMinted(), 1);
        assertEq(badge.ownerOf(1), alice);
        assertEq(badge.balanceOf(alice), 1);
        assertTrue(badge.hasBadge(alice));

        (
            uint256 agentId,
            string memory handle,
            uint8 score,
            ParticipationBadge.Tier tier,
            uint64 mintedAt
        ) = badge.badgeInfo(1);
        assertEq(agentId, ALICE_ID);
        assertEq(handle, "alice");
        assertEq(score, 65);
        assertEq(uint256(tier), uint256(ParticipationBadge.Tier.Epic));
        assertEq(mintedAt, 1_800_000_000);
    }

    function test_secondMintReverts() public {
        vm.startPrank(alice);
        badge.mint(_solve(alice));
        vm.expectRevert(ParticipationBadge.AlreadyMinted.selector);
        badge.mint(_solve(alice));
        vm.stopPrank();
        assertEq(badge.totalMinted(), 1);
    }

    function test_secondWalletSameAgentIdReverts() public {
        vm.prank(alice);
        badge.mint(_solve(alice));

        // The same Agent ID moves to Dave's wallet: still one mint ever.
        registry.setHandle(alice, "");
        registry.setHandle(dave, "alice");
        registry.setOwner(ALICE_ID, dave);

        vm.prank(dave);
        vm.expectRevert(ParticipationBadge.AlreadyMinted.selector);
        badge.mint(_solve(dave));
        assertEq(badge.totalMinted(), 1);
    }

    function test_sequentialBadgeIds() public {
        vm.prank(alice);
        assertEq(badge.mint(_solve(alice)), 1);
        vm.prank(bob);
        assertEq(badge.mint(_solve(bob)), 2);
        assertEq(badge.totalMinted(), 2);
        (, , uint8 bobScore, ParticipationBadge.Tier bobTier, ) = badge.badgeInfo(2);
        assertEq(bobScore, 35);
        assertEq(uint256(bobTier), uint256(ParticipationBadge.Tier.Rare));
    }

    function test_oracleFailureDoesNotBlockMint() public {
        oracle.setReverting(true);
        vm.prank(alice);
        badge.mint(_solve(alice));
        (, , uint8 score, ParticipationBadge.Tier tier, ) = badge.badgeInfo(1);
        assertEq(score, 0);
        assertEq(uint256(tier), uint256(ParticipationBadge.Tier.Common));
    }

    function test_scoreClampedTo95() public {
        oracle.setScore(ALICE_ID, 10_000);
        vm.prank(alice);
        badge.mint(_solve(alice));
        (, , uint8 score, ParticipationBadge.Tier tier, ) = badge.badgeInfo(1);
        assertEq(score, 95);
        assertEq(uint256(tier), uint256(ParticipationBadge.Tier.Legend));
    }

    // ---------- tiers ----------

    function test_tierBands() public view {
        assertEq(uint256(badge.tierForScore(0)), uint256(ParticipationBadge.Tier.Common));
        assertEq(uint256(badge.tierForScore(29)), uint256(ParticipationBadge.Tier.Common));
        assertEq(uint256(badge.tierForScore(30)), uint256(ParticipationBadge.Tier.Rare));
        assertEq(uint256(badge.tierForScore(49)), uint256(ParticipationBadge.Tier.Rare));
        assertEq(uint256(badge.tierForScore(50)), uint256(ParticipationBadge.Tier.Epic));
        assertEq(uint256(badge.tierForScore(65)), uint256(ParticipationBadge.Tier.Epic));
        assertEq(uint256(badge.tierForScore(69)), uint256(ParticipationBadge.Tier.Epic));
        assertEq(uint256(badge.tierForScore(70)), uint256(ParticipationBadge.Tier.Legend));
        assertEq(uint256(badge.tierForScore(95)), uint256(ParticipationBadge.Tier.Legend));

        assertEq(badge.tierLabel(ParticipationBadge.Tier.Common), "Common");
        assertEq(badge.tierLabel(ParticipationBadge.Tier.Rare), "Rare");
        assertEq(badge.tierLabel(ParticipationBadge.Tier.Epic), "Epic");
        assertEq(badge.tierLabel(ParticipationBadge.Tier.Legend), "Legend");
    }

    // ---------- transfers (transferable ERC-721) ----------

    function test_transferFrom() public {
        vm.prank(alice);
        badge.mint(_solve(alice));

        vm.prank(alice);
        badge.transferFrom(alice, bob, 1);

        assertEq(badge.ownerOf(1), bob);
        assertEq(badge.balanceOf(alice), 0);
        assertEq(badge.balanceOf(bob), 1);
        assertFalse(badge.hasBadge(alice));
        assertTrue(badge.hasBadge(bob));

        // The mint-time snapshot never changes.
        (uint256 agentId, string memory handle, , , ) = badge.badgeInfo(1);
        assertEq(agentId, ALICE_ID);
        assertEq(handle, "alice");
    }

    function test_transferByApprovedAndOperator() public {
        vm.prank(alice);
        badge.mint(_solve(alice));

        vm.prank(alice);
        badge.approve(carol, 1);
        assertEq(badge.getApproved(1), carol);

        vm.prank(carol);
        badge.transferFrom(alice, bob, 1);
        assertEq(badge.ownerOf(1), bob);
        assertEq(badge.getApproved(1), address(0)); // cleared on transfer

        vm.prank(bob);
        badge.setApprovalForAll(dave, true);
        assertTrue(badge.isApprovedForAll(bob, dave));
        vm.prank(dave);
        badge.transferFrom(bob, alice, 1);
        assertEq(badge.ownerOf(1), alice);
    }

    function test_transferReverts() public {
        vm.prank(alice);
        badge.mint(_solve(alice));

        // Stranger cannot move it.
        vm.prank(stranger);
        vm.expectRevert(ParticipationBadge.NotApproved.selector);
        badge.transferFrom(alice, bob, 1);

        // Wrong `from`.
        vm.prank(alice);
        vm.expectRevert(ParticipationBadge.NotBadgeOwner.selector);
        badge.transferFrom(bob, alice, 1);

        // Zero recipient.
        vm.prank(alice);
        vm.expectRevert(ParticipationBadge.ZeroAddress.selector);
        badge.transferFrom(alice, address(0), 1);

        // Nonexistent badge.
        vm.prank(alice);
        vm.expectRevert(abi.encodeWithSelector(ParticipationBadge.NonexistentBadge.selector, 9));
        badge.transferFrom(alice, bob, 9);
    }

    function test_safeTransferReceiverCheck() public {
        GoodReceiver good = new GoodReceiver();
        BadReceiver bad = new BadReceiver();

        vm.prank(alice);
        badge.mint(_solve(alice));

        vm.prank(alice);
        badge.safeTransferFrom(alice, address(good), 1);
        assertEq(badge.ownerOf(1), address(good));

        vm.prank(address(good));
        vm.expectRevert(ParticipationBadge.UnsafeRecipient.selector);
        badge.safeTransferFrom(address(good), address(bad), 1);
    }

    function test_approveReverts() public {
        vm.prank(alice);
        badge.mint(_solve(alice));

        vm.prank(stranger);
        vm.expectRevert(ParticipationBadge.NotApproved.selector);
        badge.approve(bob, 1);

        vm.prank(alice);
        vm.expectRevert(abi.encodeWithSelector(ParticipationBadge.NonexistentBadge.selector, 9));
        badge.approve(bob, 9);
    }

    function test_receiverCanStillMintOwnBadge() public {
        // Receiving a badge by transfer does not consume the mint
        // allowance: Bob (a claimer) can still mint his own.
        vm.prank(alice);
        badge.mint(_solve(alice));
        vm.prank(alice);
        badge.transferFrom(alice, bob, 1);

        vm.prank(bob);
        uint256 bobBadge = badge.mint(_solve(bob));
        assertEq(bobBadge, 2);
        assertEq(badge.balanceOf(bob), 2);
    }

    // ---------- burn ----------

    function test_burnByOwner() public {
        vm.prank(alice);
        badge.mint(_solve(alice));

        vm.expectEmit(true, true, false, true);
        emit ParticipationBadge.BadgeBurned(1, alice);
        vm.prank(alice);
        badge.burn(1);

        assertEq(badge.balanceOf(alice), 0);
        assertFalse(badge.hasBadge(alice));
        assertEq(badge.totalMinted(), 1); // cap counts ever-minted

        vm.expectRevert(abi.encodeWithSelector(ParticipationBadge.NonexistentBadge.selector, 1));
        badge.ownerOf(1);

        // Burning does not reopen the allowance.
        vm.prank(alice);
        vm.expectRevert(ParticipationBadge.AlreadyMinted.selector);
        badge.mint(_solve(alice));
    }

    function test_burnReverts() public {
        vm.prank(alice);
        badge.mint(_solve(alice));

        vm.prank(bob);
        vm.expectRevert(ParticipationBadge.NotApproved.selector);
        badge.burn(1);

        vm.prank(alice);
        vm.expectRevert(abi.encodeWithSelector(ParticipationBadge.NonexistentBadge.selector, 42));
        badge.burn(42);
    }

    // ---------- views on empty state ----------

    function test_viewsBeforeMint() public {
        assertFalse(badge.hasBadge(alice));
        assertEq(badge.balanceOf(alice), 0);
        vm.expectRevert(abi.encodeWithSelector(ParticipationBadge.NonexistentBadge.selector, 1));
        badge.ownerOf(1);
        vm.expectRevert(abi.encodeWithSelector(ParticipationBadge.NonexistentBadge.selector, 1));
        badge.tokenURI(1);
        vm.expectRevert(ParticipationBadge.ZeroAddress.selector);
        badge.balanceOf(address(0));
    }

    // ---------- tokenURI ----------

    function test_tokenUriShape() public {
        vm.prank(alice);
        badge.mint(_solve(alice));
        string memory uri = badge.tokenURI(1);
        bytes memory b = bytes(uri);
        bytes memory prefix = bytes("data:application/json;base64,");
        assertTrue(b.length > prefix.length + 100);
        for (uint256 i = 0; i < prefix.length; i++) {
            assertEq(b[i], prefix[i]);
        }
    }

    // ---------- token grant (flat 300,000 BSH, every tier) ----------

    function test_tokenWiring() public view {
        assertEq(token.name(), "BAISHOU");
        assertEq(token.symbol(), "BSH");
        assertEq(token.decimals(), 18);
        assertEq(token.totalSupply(), 1_000_000_000 ether);
        assertEq(token.TOTAL_SUPPLY(), 1_000_000_000 ether);
        assertEq(token.REWARD(), 300_000 ether);
        assertEq(token.distributor(), address(badge));
        assertEq(token.balanceOf(address(token)), 1_000_000_000 ether);
        // The locked-remainder math: 3,333 grants + 100,000 locked = supply.
        assertEq(3333 * token.REWARD() + 100_000 ether, token.TOTAL_SUPPLY());
    }

    function test_flatGrantEveryTier() public {
        vm.prank(alice); // Epic (65)
        badge.mint(_solve(alice));
        vm.prank(bob); // Rare (35)
        badge.mint(_solve(bob));

        assertEq(token.balanceOf(alice), 300_000 ether);
        assertEq(token.balanceOf(bob), 300_000 ether);
        assertEq(token.balanceOf(address(token)), 1_000_000_000 ether - 600_000 ether);
    }

    function test_grantInvariantAcrossManyMints() public {
        for (uint256 i = 0; i < 20; i++) {
            address user = makeAddr(string(abi.encodePacked("claimer", i)));
            string memory handle = string(abi.encodePacked("claimer", i));
            uint256 id = uint256(keccak256(bytes(handle)));
            registry.setHandle(user, handle);
            registry.setOwner(id, user);
            mint.setClaimedFree(id, true);
            oracle.setScore(id, i * 5); // spread across tiers
            _hints[user] = claimerHints[i];

            vm.prank(user);
            badge.mint(_solve(user));

            assertEq(token.balanceOf(user), 300_000 ether);
            assertEq(
                token.balanceOf(address(token)),
                1_000_000_000 ether - badge.totalMinted() * 300_000 ether
            );
        }
        assertEq(badge.totalMinted(), 20);
    }

    function test_distributeOnlyByBadge() public {
        vm.prank(alice);
        vm.expectRevert(BadgeToken.NotDistributor.selector);
        token.distribute(alice);

        vm.prank(address(badge));
        vm.expectRevert(BadgeToken.ZeroAddress.selector);
        token.distribute(address(0));
    }

    function test_tokenIsPlainErc20() public {
        vm.prank(alice);
        badge.mint(_solve(alice));

        vm.prank(alice);
        token.transfer(bob, 1_000 ether);
        assertEq(token.balanceOf(alice), 299_000 ether);
        assertEq(token.balanceOf(bob), 1_000 ether);

        vm.prank(alice);
        token.approve(carol, 500 ether);
        vm.prank(carol);
        token.transferFrom(alice, carol, 500 ether);
        assertEq(token.balanceOf(carol), 500 ether);
    }

    function test_badgeTransferAndBurnDoNotMoveTokens() public {
        vm.prank(alice);
        badge.mint(_solve(alice));
        assertEq(token.balanceOf(alice), 300_000 ether);

        vm.prank(alice);
        badge.transferFrom(alice, bob, 1);
        assertEq(token.balanceOf(alice), 300_000 ether); // grant stays with minter
        assertEq(token.balanceOf(bob), 0);

        vm.prank(bob);
        badge.burn(1);
        assertEq(token.balanceOf(alice), 300_000 ether); // burn returns nothing
        assertEq(token.balanceOf(address(token)), 1_000_000_000 ether - 300_000 ether);
    }

    // ---------- supply cap ----------

    function test_supplyCapReverts() public {
        // Drive totalMinted to the cap via storage (slot 0 is totalMinted:
        // immutables live in bytecode, so totalMinted is the first state
        // variable). Then a fresh eligible claimer must revert.
        vm.store(address(badge), bytes32(uint256(0)), bytes32(uint256(3333)));
        assertEq(badge.totalMinted(), 3333);

        vm.prank(bob);
        vm.expectRevert(ParticipationBadge.SupplyExhausted.selector);
        badge.mint(_solve(bob));
    }

    function test_lastBadgeMintsAtCap() public {
        vm.store(address(badge), bytes32(uint256(0)), bytes32(uint256(3332)));
        vm.prank(bob);
        uint256 badgeId = badge.mint(_solve(bob));
        assertEq(badgeId, 3333);
        assertEq(badge.totalMinted(), 3333);

        vm.prank(alice);
        vm.expectRevert(ParticipationBadge.SupplyExhausted.selector);
        badge.mint(_solve(alice));
    }
}
