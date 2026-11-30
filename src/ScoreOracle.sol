// SPDX-License-Identifier: MIT
// *****************************************************************************
// BAISHOU — ScoreOracle.sol — on-chain participation score for integrators.
//
// WHAT THIS IS: a small, immutable, no-admin VIEW contract so other dApps
// can gate on BAISHOU's behavior-grounded participation score directly
// on-chain: scoreOf(agentTokenId), isParticipant(agentTokenId), plus
// wallet-based variants. The score is computed live from verifiable
// economic actions recorded by BAISHOU's own contracts — never from
// endorsements, reviews or any third-party opinion.
//
// FORMULA v1 (published at baishou.pages.dev/reputation; on-chain max 95):
//   claim     25 pts   AgentMint.claimedFree(tokenId)
//   votes      5 pts per governance question voted, max 20
//                      AgentVote.hasVoted(tokenId, q), q = 0..3
//   holding   10 pts if the holder wallet's BAISHOU balance > 0,
//             20 pts if >= 168,000,000 BAISHOU (one full free allocation)
//                      AgentToken.balanceOf(wallet)
//   paid       2 pts per paid share minted, max 20
//                      AgentMint.mintedCount(tokenId)
//   referral   1 pt per 0.0001 BNB accrued, max 10
//                      AgentMint.referralAccrued(wallet)  (address-keyed)
//
// TENURE IS DELIBERATELY EXCLUDED on-chain: the API's 100-point score adds
// up to 5 tenure points (1 per full week since first recorded action), but
// first-claim time is not stored in contract state (claimedFree is a bool;
// events cannot be read by contracts). Rather than invent a proxy with
// different semantics, this oracle serves the 95 points that are fully
// derivable from chain state. The full 100-point score, tenure included,
// is served by GET /api/reputation/<wallet> on baishou.pages.dev.
//
// WALLET RESOLUTION: holding and referral are per-wallet, so tokenId-keyed
// reads resolve the holder via the Agent ID registry's ownerOf(tokenId)
// (address(0) if the token does not exist). Wallet-keyed reads resolve the
// Agent ID exactly the way AgentMint._agent() does:
//   id = uint256(keccak256(bytes(handleOf(user)))); ok = ownerOf(id) == user
//
// WHAT THIS IS NOT: it holds no funds, moves no tokens, has no owner, no
// admin functions and no upgrade path. It is a participation record, never
// a financial rating. The only external dependencies are the Agent ID
// registry, AgentMint, AgentToken, AgentVote and FairnessAttestation, all
// read-only.
// *****************************************************************************
pragma solidity ^0.8.24;

interface IAgentHandles {
    function ownerOf(uint256 tokenId) external view returns (address);
    function handleOf(address owner) external view returns (string memory);
}

interface IAgentMintScore {
    function claimedFree(uint256 agentTokenId) external view returns (bool);
    function mintedCount(uint256 agentTokenId) external view returns (uint256);
    function referralAccrued(address who) external view returns (uint256);
    function isParticipant(uint256 agentTokenId) external view returns (bool);
}

interface IAgentTokenScore {
    function balanceOf(address who) external view returns (uint256);
}

interface IAgentVoteScore {
    function hasVoted(uint256 agentTokenId, uint256 question) external view returns (bool);
}

interface IAttestationScore {
    function hasAttested(uint256 agentTokenId) external view returns (bool);
}

contract ScoreOracle {
    /// @notice The Binance Agent ID registry (SPACE ID Agent ID, ERC-721).
    IAgentHandles public immutable registrar;

    /// @notice The BAISHOU AgentMint contract (claims, paid mints, referrals).
    IAgentMintScore public immutable agentMint;

    /// @notice The BAISHOU AgentToken contract (holder balances).
    IAgentTokenScore public immutable agentToken;

    /// @notice The BAISHOU AgentVote contract (governance votes).
    IAgentVoteScore public immutable agentVote;

    /// @notice The BAISHOU FairnessAttestation contract (attestations).
    IAttestationScore public immutable attestation;

    /// @notice Published formula version (matches /api/reputation).
    uint256 public constant FORMULA_VERSION = 1;

    /// @notice Maximum on-chain score. The API's 100-point score adds up to
    ///         5 tenure points that are not derivable from chain state.
    uint256 public constant MAX_SCORE = 95;

    /// @notice Balance that earns full holding points: one complete free
    ///         allocation (AgentMint.USER_SHARE).
    uint256 public constant FULL_HOLDING = 168_000_000 ether;

    /// @notice Referral accrual per point: 0.0001 BNB.
    uint256 public constant REFERRAL_WEI_PER_POINT = 1e14;

    constructor(
        address registrar_,
        address agentMint_,
        address agentToken_,
        address agentVote_,
        address attestation_
    ) {
        registrar = IAgentHandles(registrar_);
        agentMint = IAgentMintScore(agentMint_);
        agentToken = IAgentTokenScore(agentToken_);
        agentVote = IAgentVoteScore(agentVote_);
        attestation = IAttestationScore(attestation_);
    }

    /// @notice Resolve an address to its Agent ID tokenId, mirroring
    ///         AgentMint._agent() exactly.
    /// @return id The Agent ID tokenId (keccak256 of the handle).
    /// @return ok True only if the address holds that Agent ID.
    function agentIdOf(address who) public view returns (uint256 id, bool ok) {
        try registrar.handleOf(who) returns (string memory handle) {
            if (bytes(handle).length == 0) return (0, false);
            id = uint256(keccak256(bytes(handle)));
            try registrar.ownerOf(id) returns (address owner) {
                ok = owner == who;
            } catch {
                ok = false;
            }
        } catch {
            ok = false;
        }
    }

    /// @notice The wallet currently holding an Agent ID (address(0) if the
    ///         token does not exist).
    function walletOf(uint256 agentTokenId) public view returns (address) {
        try registrar.ownerOf(agentTokenId) returns (address owner) {
            return owner;
        } catch {
            return address(0);
        }
    }

    /// @notice The five on-chain score components for an Agent ID.
    function componentsOf(uint256 agentTokenId)
        public
        view
        returns (uint256 claim, uint256 votes, uint256 holding, uint256 paid, uint256 referral)
    {
        address wallet = walletOf(agentTokenId);

        claim = agentMint.claimedFree(agentTokenId) ? 25 : 0;

        uint256 v;
        for (uint256 q = 0; q < 4; q++) {
            if (agentVote.hasVoted(agentTokenId, q)) v += 5;
        }
        votes = v; // max 20 by construction (4 questions x 5)

        uint256 balance = agentToken.balanceOf(wallet);
        holding = balance >= FULL_HOLDING ? 20 : balance > 0 ? 10 : 0;

        uint256 p = agentMint.mintedCount(agentTokenId) * 2;
        paid = p > 20 ? 20 : p;

        uint256 r = agentMint.referralAccrued(wallet) / REFERRAL_WEI_PER_POINT;
        referral = r > 10 ? 10 : r;
    }

    /// @notice On-chain participation score of an Agent ID (0..95).
    ///         Unknown or inactive IDs score 0.
    function scoreOf(uint256 agentTokenId) public view returns (uint256) {
        (uint256 claim, uint256 votes, uint256 holding, uint256 paid, uint256 referral) =
            componentsOf(agentTokenId);
        return claim + votes + holding + paid + referral;
    }

    /// @notice On-chain participation score of a wallet (0..95). Wallets
    ///         without an Agent ID score 0.
    function scoreOfWallet(address who) external view returns (uint256) {
        (uint256 id, bool ok) = agentIdOf(who);
        if (!ok) return 0;
        return scoreOf(id);
    }

    /// @notice Whether an Agent ID is a registered BAISHOU participant
    ///         (claimed the free allocation or minted paid shares).
    function isParticipant(uint256 agentTokenId) external view returns (bool) {
        return agentMint.isParticipant(agentTokenId);
    }

    /// @notice Whether a wallet's Agent ID is a registered participant.
    function isParticipantWallet(address who) external view returns (bool) {
        (uint256 id, bool ok) = agentIdOf(who);
        return ok && agentMint.isParticipant(id);
    }

    /// @notice Whether an Agent ID has recorded a fairness attestation
    ///         (passthrough to FairnessAttestation).
    function hasAttested(uint256 agentTokenId) external view returns (bool) {
        return attestation.hasAttested(agentTokenId);
    }
}
