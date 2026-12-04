// SPDX-License-Identifier: MIT
// *****************************************************************************
// BAISHOU — BadgeToken.sol — the participation reward token (BAISHOU / BSH).
//
// WHAT THIS IS: a plain ERC-20 with a fixed supply of 1,000,000,000 tokens,
// minted once at construction to this contract's own balance. The ONLY way
// tokens ever leave this contract is distribute(), callable only by the
// ParticipationBadge contract, which sends a FLAT 300,000 tokens to every
// badge minter — identical for every tier, every wallet, every time.
// Tier affects badge art and status only, never the token amount:
// same price, same cap, same rules.
//
// THE MATH: 3,333 badges x 300,000 = 999,900,000 distributed at most.
// The remaining 100,000 tokens can never move: there is no admin, no
// withdraw, no mint function and no other transfer path out of this
// contract's balance. They stay locked here forever, by construction.
//
// WHAT THIS IS NOT: no owner, no admin functions, no upgrade path, no
// burn, no fees, no taxes. The distributor (the badge contract) is set
// once in the constructor and can never change.
// *****************************************************************************
pragma solidity ^0.8.24;

import {ERC20} from "./vendor/openzeppelin/token/ERC20/ERC20.sol";

contract BadgeToken is ERC20 {
    /// @notice Fixed total supply: 1,000,000,000 tokens (18 decimals).
    uint256 public constant TOTAL_SUPPLY = 1_000_000_000 ether;

    /// @notice Flat reward per badge mint: 300,000 tokens, every tier.
    uint256 public constant REWARD = 300_000 ether;

    /// @notice The ParticipationBadge contract — the only caller allowed
    ///         to distribute rewards. Immutable.
    address public immutable distributor;

    event RewardDistributed(address indexed to, uint256 amount);

    error NotDistributor();
    error ZeroAddress();

    constructor(address distributor_) ERC20("BAISHOU", "BSH") {
        if (distributor_ == address(0)) revert ZeroAddress();
        distributor = distributor_;
        _mint(address(this), TOTAL_SUPPLY);
    }

    /// @notice Send the flat badge reward to a minter. Callable only by
    ///         the ParticipationBadge contract, only inside its mint().
    function distribute(address to) external {
        if (msg.sender != distributor) revert NotDistributor();
        if (to == address(0)) revert ZeroAddress();
        _transfer(address(this), to, REWARD);
        emit RewardDistributed(to, REWARD);
    }
}
