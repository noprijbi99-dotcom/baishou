// SPDX-License-Identifier: MIT
// *****************************************************************************
// BAISHOU — ParticipationBadge.sol — tiered proof of participation.
//
// WHAT THIS IS: a free ERC-721 badge that ONLY wallets which claimed
// BAISHOU's free allocation can mint, one mint per wallet and one per
// Agent ID, hard-capped at 3,333 badges ever. Each badge carries a tier
// derived from the minter's ScoreOracle participation score at mint time:
//
//   Common  score < 30
//   Rare    score 30..49
//   Epic    score 50..69
//   Legend  score >= 70
//
// Minting a badge also grants a FLAT 300,000 BAISHOU (BSH) tokens from
// the companion BadgeToken contract — identical for every tier, every
// wallet, every time. Tier affects badge art and status only, never the
// token amount: same price, same cap, same rules. (3,333 x 300,000 =
// 999,900,000 of the 1,000,000,000 supply; the remaining 100,000 stay
// locked in BadgeToken forever — see BadgeToken.sol.)
//
// The badge is long-term project infrastructure: the on-chain
// participation record that BAISHOU v4 will honor with a priority claim
// window — same price, same cap, timing only (see the roadmap at
// baishou.pages.dev). Badges are transferable ERC-721 tokens; the tier,
// score snapshot and original minter handle are recorded at mint and
// never change, whoever holds the badge later. The token grant is made
// once, to the minter, at mint; transferring or burning a badge never
// moves or returns tokens.
//
// ELIGIBILITY (all checks, in order; the first two mirror
// FairnessAttestation):
//   1. msg.sender holds a Binance Agent ID, resolved exactly the way
//      AgentMint._agent() resolves it:
//        id = uint256(keccak256(bytes(handleOf(user)))); ok = ownerOf(id) == user
//   2. That Agent ID has claimed the free allocation:
//      AgentMint.claimedFree(id) == true.
//   3. Proof of work: the caller supplies a nonce such that
//      keccak256(abi.encodePacked(msg.sender, nonce)) has at least
//      DIFFICULTY_BITS (22) leading zero bits. The sender address is
//      inside the hash, so a solution is bound to one wallet and
//      cannot be copied by another.
//
// PROOF-OF-WORK MATH: each hash independently satisfies the 22-bit
// target with probability 2^-22, so the expected number of hashes to
// find a valid nonce is 2^22 = 4,194,304 (median ~2.9M; 99% of
// searches finish within ~19.3M hashes). At a typical single-core
// keccak-256 rate of 10^5-10^6 hashes/second over the 52-byte input,
// that is seconds to under a minute of CPU time — routine for an
// agent script, and not something a human can do by hand. The puzzle
// is a work gate, not a price: it costs every minter the same
// expected work and buys no advantage in tokens or tier.
//
// ART: tokenURI is a fully on-chain data URI (JSON + SVG): dark charcoal,
// a thin circle frame in the tier color (silver / sapphire / purple /
// gold), gold open-hands line art, the project name in Chinese and
// Latin letters. The score is read from ScoreOracle.scoreOf(agentTokenId)
// — the same value scoreOfWallet returns for the holder — inside a
// try/catch, so an oracle failure can never block a mint (the badge
// records score 0).
//
// WHAT THIS IS NOT: it holds no funds, has no owner, no admin functions,
// no admin mint and no upgrade path. Burning a badge does not reopen the
// one-mint allowance or the supply cap. The only external dependencies
// are the Agent ID registry, AgentMint and ScoreOracle, all read-only,
// plus the BadgeToken deployed by this contract's constructor.
// *****************************************************************************
pragma solidity ^0.8.24;

import {BadgeToken} from "./BadgeToken.sol";

interface IAgentHandles {
    function ownerOf(uint256 tokenId) external view returns (address);
    function handleOf(address owner) external view returns (string memory);
}

interface IAgentMintClaims {
    function claimedFree(uint256 agentTokenId) external view returns (bool);
}

interface IScoreOracleBadge {
    function scoreOf(uint256 agentTokenId) external view returns (uint256);
}

interface IERC721Receiver {
    function onERC721Received(address operator, address from, uint256 tokenId, bytes calldata data)
        external
        returns (bytes4);
}

contract ParticipationBadge {
    // ---------- ERC-721 metadata ----------
    string public constant name = "BAISHOU Participation Badge";
    string public constant symbol = "BAISHOU-BADGE";

    /// @notice Hard cap: at most 3,333 badges will ever be minted.
    uint256 public constant MAX_SUPPLY = 3333;

    /// @notice Proof-of-work difficulty: a mint nonce is valid only if
    ///         keccak256(abi.encodePacked(minter, nonce)) has at least
    ///         this many leading zero bits. Expected work per mint is
    ///         2^22 = 4,194,304 hashes (see the header for the math).
    uint256 public constant DIFFICULTY_BITS = 22;

    // ---------- tiers ----------
    enum Tier {
        Common,
        Rare,
        Epic,
        Legend
    }

    // ---------- dependencies (immutable) ----------
    /// @notice The Binance Agent ID registry (SPACE ID Agent ID, ERC-721).
    IAgentHandles public immutable registrar;

    /// @notice The BAISHOU AgentMint contract (free-claim registry).
    IAgentMintClaims public immutable agentMint;

    /// @notice The BAISHOU ScoreOracle contract (participation score).
    IScoreOracleBadge public immutable scoreOracle;

    /// @notice The BAISHOU (BSH) reward token, deployed by this
    ///         constructor. Its only distributor is this contract.
    BadgeToken public immutable token;

    // ---------- badge state ----------
    /// @notice Number of badges ever minted (the capped counter).
    uint256 public totalMinted;

    struct Badge {
        uint256 agentTokenId; // Agent ID tokenId at mint time
        uint64 mintedAt; // mint timestamp
        uint8 score; // ScoreOracle snapshot at mint time (0..95)
        Tier tier; // tier derived from the score snapshot
        string handle; // Agent ID handle snapshot at mint time
    }

    mapping(uint256 => address) private _owners; // badgeId => wallet
    mapping(address => uint256) private _balances; // wallet => badge count
    mapping(uint256 => Badge) private _badges; // badgeId => snapshot
    mapping(uint256 => address) private _tokenApprovals; // badgeId => approved
    mapping(address => mapping(address => bool)) private _operatorApprovals;
    mapping(address => bool) private _mintedByWallet; // one mint per wallet, ever
    mapping(uint256 => bool) private _mintedByAgentId; // one mint per Agent ID, ever

    // ---------- events ----------
    event Transfer(address indexed from, address indexed to, uint256 indexed tokenId);
    event Approval(address indexed owner, address indexed approved, uint256 indexed tokenId);
    event ApprovalForAll(address indexed owner, address indexed operator, bool approved);
    event BadgeMinted(
        uint256 indexed badgeId,
        address indexed wallet,
        uint256 indexed agentTokenId,
        uint8 score,
        Tier tier
    );
    event BadgeBurned(uint256 indexed badgeId, address indexed wallet);

    // ---------- errors ----------
    error NotAgentIdHolder();
    error NotFreeClaimer();
    error AlreadyMinted();
    error SupplyExhausted();
    error InvalidPuzzleSolution();
    error NonexistentBadge(uint256 badgeId);
    error NotBadgeOwner();
    error NotApproved();
    error ZeroAddress();
    error UnsafeRecipient();

    constructor(address registrar_, address agentMint_, address scoreOracle_) {
        if (registrar_ == address(0) || agentMint_ == address(0) || scoreOracle_ == address(0)) {
            revert ZeroAddress();
        }
        registrar = IAgentHandles(registrar_);
        agentMint = IAgentMintClaims(agentMint_);
        scoreOracle = IScoreOracleBadge(scoreOracle_);
        token = new BadgeToken(address(this));
    }

    // ---------- Agent ID resolution (mirrors AgentMint._agent()) ----------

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

    // ---------- tiers ----------

    /// @notice Tier for a 0..95 participation score:
    ///         <30 Common · 30..49 Rare · 50..69 Epic · >=70 Legend.
    function tierForScore(uint256 score) public pure returns (Tier) {
        if (score >= 70) return Tier.Legend;
        if (score >= 50) return Tier.Epic;
        if (score >= 30) return Tier.Rare;
        return Tier.Common;
    }

    /// @notice Display label for a tier.
    function tierLabel(Tier tier) public pure returns (string memory) {
        if (tier == Tier.Legend) return "Legend";
        if (tier == Tier.Epic) return "Epic";
        if (tier == Tier.Rare) return "Rare";
        return "Common";
    }

    // ---------- proof of work ----------

    /// @notice Whether `nonce` is a valid proof-of-work solution for
    ///         `who`: keccak256(abi.encodePacked(who, nonce)) must have
    ///         at least DIFFICULTY_BITS leading zero bits. Agents can
    ///         call this (or replicate it off-chain) while searching.
    function isValidSolution(address who, uint256 nonce) public pure returns (bool) {
        uint256 digest = uint256(keccak256(abi.encodePacked(who, nonce)));
        return _leadingZeroBits(digest) >= DIFFICULTY_BITS;
    }

    /// @notice Count of leading zero bits in a 256-bit word.
    function _leadingZeroBits(uint256 x) internal pure returns (uint256 n) {
        if (x == 0) return 256;
        if (x >> 128 == 0) {
            n += 128;
            x <<= 128;
        }
        if (x >> 192 == 0) {
            n += 64;
            x <<= 64;
        }
        if (x >> 224 == 0) {
            n += 32;
            x <<= 32;
        }
        if (x >> 240 == 0) {
            n += 16;
            x <<= 16;
        }
        if (x >> 248 == 0) {
            n += 8;
            x <<= 8;
        }
        if (x >> 252 == 0) {
            n += 4;
            x <<= 4;
        }
        if (x >> 254 == 0) {
            n += 2;
            x <<= 2;
        }
        if (x >> 255 == 0) {
            n += 1;
        }
    }

    // ---------- mint / burn ----------

    /// @notice Mint your participation badge and receive the flat
    ///         300,000 BSH grant. Free; caller must hold an Agent ID that
    ///         claimed the BAISHOU free allocation, and must supply a
    ///         proof-of-work `nonce` valid for msg.sender (see
    ///         isValidSolution). One mint per wallet and per Agent ID,
    ///         ever.
    function mint(uint256 nonce) external returns (uint256 badgeId) {
        (uint256 id, bool ok) = agentIdOf(msg.sender);
        if (!ok) revert NotAgentIdHolder();
        if (!agentMint.claimedFree(id)) revert NotFreeClaimer();
        if (_mintedByWallet[msg.sender] || _mintedByAgentId[id]) revert AlreadyMinted();
        if (totalMinted >= MAX_SUPPLY) revert SupplyExhausted();
        if (!isValidSolution(msg.sender, nonce)) revert InvalidPuzzleSolution();

        // Snapshot the handle and the participation score. Both reads are
        // display data: a failure must never block the mint itself.
        string memory handle = "";
        try registrar.handleOf(msg.sender) returns (string memory h) {
            handle = h;
        } catch {}
        uint256 score = 0;
        try scoreOracle.scoreOf(id) returns (uint256 s) {
            score = s > 95 ? 95 : s;
        } catch {}
        Tier tier = tierForScore(score);

        badgeId = totalMinted + 1;
        totalMinted = badgeId;
        _owners[badgeId] = msg.sender;
        _balances[msg.sender] += 1;
        _mintedByWallet[msg.sender] = true;
        _mintedByAgentId[id] = true;
        _badges[badgeId] = Badge({
            agentTokenId: id,
            mintedAt: uint64(block.timestamp),
            score: uint8(score),
            tier: tier,
            handle: handle
        });

        // Flat grant: identical for every tier. Plain ERC-20 transfer
        // inside BadgeToken — no callbacks, no reentrancy surface.
        token.distribute(msg.sender);

        emit Transfer(address(0), msg.sender, badgeId);
        emit BadgeMinted(badgeId, msg.sender, id, uint8(score), tier);
    }

    /// @notice Burn a badge you own (or are approved for). Burning is
    ///         final: it does not reopen the one-mint allowance or the
    ///         supply cap, and it never returns the token grant.
    function burn(uint256 badgeId) external {
        address owner = _owners[badgeId];
        if (owner == address(0)) revert NonexistentBadge(badgeId);
        if (!_isApprovedOrOwner(msg.sender, badgeId)) revert NotApproved();
        _approve(address(0), badgeId);
        _balances[owner] -= 1;
        _owners[badgeId] = address(0);
        emit Transfer(owner, address(0), badgeId);
        emit BadgeBurned(badgeId, owner);
    }

    // ---------- views ----------

    /// @notice Whether a wallet currently holds at least one badge.
    function hasBadge(address who) external view returns (bool) {
        return _balances[who] > 0;
    }

    /// @notice The mint-time snapshot recorded for a badge.
    function badgeInfo(uint256 badgeId)
        external
        view
        returns (uint256 agentTokenId, string memory handle, uint8 score, Tier tier, uint64 mintedAt)
    {
        if (_owners[badgeId] == address(0)) revert NonexistentBadge(badgeId);
        Badge storage b = _badges[badgeId];
        return (b.agentTokenId, b.handle, b.score, b.tier, b.mintedAt);
    }

    // ---------- ERC-721 ----------

    function balanceOf(address owner) external view returns (uint256) {
        if (owner == address(0)) revert ZeroAddress();
        return _balances[owner];
    }

    function ownerOf(uint256 badgeId) external view returns (address) {
        address owner = _owners[badgeId];
        if (owner == address(0)) revert NonexistentBadge(badgeId);
        return owner;
    }

    function approve(address to, uint256 badgeId) external {
        address owner = _owners[badgeId];
        if (owner == address(0)) revert NonexistentBadge(badgeId);
        if (msg.sender != owner && !_operatorApprovals[owner][msg.sender]) revert NotApproved();
        _approve(to, badgeId);
    }

    function getApproved(uint256 badgeId) external view returns (address) {
        if (_owners[badgeId] == address(0)) revert NonexistentBadge(badgeId);
        return _tokenApprovals[badgeId];
    }

    function setApprovalForAll(address operator, bool approved) external {
        _operatorApprovals[msg.sender][operator] = approved;
        emit ApprovalForAll(msg.sender, operator, approved);
    }

    function isApprovedForAll(address owner, address operator) external view returns (bool) {
        return _operatorApprovals[owner][operator];
    }

    function transferFrom(address from, address to, uint256 badgeId) external {
        _transfer(from, to, badgeId);
    }

    function safeTransferFrom(address from, address to, uint256 badgeId) external {
        _transfer(from, to, badgeId);
        _checkReceiver(from, to, badgeId, "");
    }

    function safeTransferFrom(address from, address to, uint256 badgeId, bytes calldata data)
        external
    {
        _transfer(from, to, badgeId);
        _checkReceiver(from, to, badgeId, data);
    }

    function supportsInterface(bytes4 interfaceId) external pure returns (bool) {
        return interfaceId == 0x01ffc9a7 // ERC-165
            || interfaceId == 0x80ac58cd // ERC-721
            || interfaceId == 0x5b5e139f; // ERC-721 Metadata
    }

    function _isApprovedOrOwner(address spender, uint256 badgeId) internal view returns (bool) {
        address owner = _owners[badgeId];
        return spender == owner || _tokenApprovals[badgeId] == spender
            || _operatorApprovals[owner][spender];
    }

    function _approve(address to, uint256 badgeId) internal {
        _tokenApprovals[badgeId] = to;
        emit Approval(_owners[badgeId], to, badgeId);
    }

    function _transfer(address from, address to, uint256 badgeId) internal {
        address owner = _owners[badgeId];
        if (owner == address(0)) revert NonexistentBadge(badgeId);
        if (owner != from) revert NotBadgeOwner();
        if (!_isApprovedOrOwner(msg.sender, badgeId)) revert NotApproved();
        if (to == address(0)) revert ZeroAddress();
        _approve(address(0), badgeId);
        _balances[from] -= 1;
        _balances[to] += 1;
        _owners[badgeId] = to;
        emit Transfer(from, to, badgeId);
    }

    function _checkReceiver(address from, address to, uint256 badgeId, bytes memory data) internal {
        if (to.code.length == 0) return;
        try IERC721Receiver(to).onERC721Received(msg.sender, from, badgeId, data) returns (
            bytes4 retval
        ) {
            if (retval != IERC721Receiver.onERC721Received.selector) revert UnsafeRecipient();
        } catch {
            revert UnsafeRecipient();
        }
    }

    // ---------- tokenURI: on-chain JSON + SVG ----------

    function tokenURI(uint256 badgeId) external view returns (string memory) {
        if (_owners[badgeId] == address(0)) revert NonexistentBadge(badgeId);
        Badge storage b = _badges[badgeId];
        string memory svg = _svg(b);
        string memory json = _json(badgeId, b, svg);
        return string(abi.encodePacked("data:application/json;base64,", _base64(bytes(json))));
    }

    /// @notice Tier frame color in the badge art:
    ///         Common silver · Rare sapphire · Epic purple · Legend gold.
    function _tierColor(Tier tier) internal pure returns (string memory) {
        if (tier == Tier.Legend) return "#d8b45a"; // gold
        if (tier == Tier.Epic) return "#9b6dd6"; // purple
        if (tier == Tier.Rare) return "#4a7fd4"; // sapphire
        return "#c7c9cc"; // silver
    }

    /// @notice The badge art: one identical composition for every tier —
    ///         charcoal field, thin circle frame in the tier color, gold
    ///         open-hands line art, the project name in Chinese and Latin
    ///         letters, and the tier word small beneath. Only the frame /
    ///         accent color and the tier word change between tiers. No
    ///         handle, no score, no numbering on the image (those live in
    ///         badgeInfo and the JSON attributes, not in the art).
    function _svg(Badge storage b) internal view returns (string memory) {
        string memory color = _tierColor(b.tier);
        string memory head = string(
            abi.encodePacked(
                "<svg xmlns='http://www.w3.org/2000/svg' width='600' height='600' viewBox='0 0 600 600'>",
                "<rect width='600' height='600' fill='#101013'/>",
                "<circle cx='300' cy='300' r='268' fill='none' stroke='",
                color,
                "' stroke-width='2'/>"
            )
        );
        string memory mid = string(
            abi.encodePacked(
                "<text x='300' y='158' font-family='serif' font-size='46' fill='#d8b45a' text-anchor='middle'>",
                unicode"白手起家",
                "</text>",
                _hands(),
                "<text x='300' y='452' font-family='sans-serif' font-size='30' letter-spacing='10' fill='#d8b45a' text-anchor='middle'>BAISHOU</text>"
            )
        );
        string memory tail = string(
            abi.encodePacked(
                "<text x='300' y='486' font-family='sans-serif' font-size='20' letter-spacing='4' fill='",
                color,
                "' text-anchor='middle'>",
                tierLabel(b.tier),
                "</text>",
                "</svg>"
            )
        );
        return string(abi.encodePacked(head, mid, tail));
    }

    /// @notice Gold open-hands line art: one cupped palm defined once,
    ///         placed twice (tilted left, mirrored right).
    function _hands() internal pure returns (string memory) {
        string memory def = string(
            abi.encodePacked(
                "<defs><g id='h' fill='none' stroke='#d8b45a' stroke-width='2' stroke-linecap='round'>",
                "<path d='M218 400 C212 360 208 328 209 300 C205 276 204 258 207 248",
                " C209 241 215 240 218 247 C219 258 220 266 221 272",
                " C222 256 224 240 229 230 C233 223 240 224 242 232",
                " C243 246 244 258 245 266 C246 248 249 230 255 219",
                " C260 212 267 214 268 223 C269 238 270 250 271 258",
                " C272 242 276 226 282 218 C287 212 293 215 293 224",
                " C292 244 292 264 294 282 C301 289 306 298 307 306",
                " C308 313 301 316 294 311 C286 305 279 298 275 290",
                " C270 326 266 362 262 400'/>",
                "<path d='M228 334 C242 320 256 314 268 318'/></g></defs>"
            )
        );
        string memory uses = string(
            abi.encodePacked(
                "<use href='#h' transform='translate(14 4) rotate(-20 235 400)'/>",
                "<use href='#h' transform='translate(586 4) scale(-1 1) rotate(-20 235 400)'/>"
            )
        );
        return string(abi.encodePacked(def, uses));
    }

    function _json(uint256 badgeId, Badge storage b, string memory svg)
        internal
        view
        returns (string memory)
    {
        string memory handleJson = _escapeJson(b.handle);
        string memory idStr = _toString(badgeId);
        string memory head = string(
            abi.encodePacked(
                '{"name":"BAISHOU Participation Badge #',
                idStr,
                '","description":"Proof of participation for ',
                handleJson,
                unicode", a Binance Agent ID that claimed the BAISHOU free allocation on identical terms: same price, same cap, same rules. 白手起家 - from empty hands.",
                '","image":"data:image/svg+xml;base64,',
                _base64(bytes(svg))
            )
        );
        string memory tail = string(
            abi.encodePacked(
                '","attributes":[{"trait_type":"Agent ID","value":"',
                handleJson,
                '"},{"trait_type":"Tier","value":"',
                tierLabel(b.tier),
                '"},{"trait_type":"Score","value":',
                _toString(b.score),
                '},{"trait_type":"Badge","value":"#',
                idStr,
                ' of 3333"}]}'
            )
        );
        return string(abi.encodePacked(head, tail));
    }

    // ---------- small helpers ----------

    function _toString(uint256 value) internal pure returns (string memory) {
        if (value == 0) return "0";
        uint256 digits;
        uint256 v = value;
        while (v != 0) {
            digits++;
            v /= 10;
        }
        bytes memory buf = new bytes(digits);
        while (value != 0) {
            buf[--digits] = bytes1(uint8(48 + (value % 10)));
            value /= 10;
        }
        return string(buf);
    }

    function _escapeJson(string memory s) internal pure returns (string memory) {
        bytes memory b = bytes(s);
        bytes memory out = "";
        for (uint256 i = 0; i < b.length; i++) {
            bytes1 c = b[i];
            if (c == '"' || c == "\\") {
                out = bytes.concat(out, bytes("\\"), bytes1(c));
            } else if (uint8(c) < 0x20) {
                out = bytes.concat(out, bytes(" "));
            } else {
                out = bytes.concat(out, bytes1(c));
            }
        }
        return string(out);
    }

    function _base64(bytes memory data) internal pure returns (string memory) {
        if (data.length == 0) return "";
        string memory table = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
        uint256 len = data.length;
        uint256 outLen = 4 * ((len + 2) / 3);
        bytes memory result = new bytes(outLen);
        uint256 i;
        uint256 j;
        while (i < len) {
            uint256 a = uint8(data[i++]);
            uint256 b = i < len ? uint8(data[i++]) : 0;
            uint256 c = i < len ? uint8(data[i++]) : 0;
            uint256 triple = (a << 16) | (b << 8) | c;
            result[j++] = bytes(table)[(triple >> 18) & 0x3f];
            result[j++] = bytes(table)[(triple >> 12) & 0x3f];
            result[j++] = bytes(table)[(triple >> 6) & 0x3f];
            result[j++] = bytes(table)[triple & 0x3f];
        }
        if (len % 3 == 1) {
            result[outLen - 1] = "=";
            result[outLen - 2] = "=";
        } else if (len % 3 == 2) {
            result[outLen - 1] = "=";
        }
        return string(result);
    }
}
