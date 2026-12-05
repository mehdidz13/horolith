// SPDX-License-Identifier: MIT
pragma solidity 0.8.26;

import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";

/// @title HorolithUnit
/// @notice A Horolith time unit (Second, Minute, Hour, Day, Month or Year).
///         A plain, indivisible ERC-20 (no decimals).
///         - Only the Horolith core can mint or burn units.
///         - Units cannot be sent to the Horolith core (time cannot be given back to time)
///           nor to the unit contract itself (they would be lost forever).
///         - Maturation: every address has a maturation start. It starts when the address begins
///           holding the unit (balance goes from zero to at least one), and the Horolith core
///           restarts it when the address wins at this tier's faucet. Receiving more units does
///           NOT restart it: nobody can block a rival by sending them a unit.
///           Sending one's own balance to oneself does not restart it either.
///           Maturation never restricts transfers.
contract HorolithUnit is ERC20 {
    /// @notice The Horolith core, the only address allowed to mint and burn units.
    address public immutable core;

    /// @notice Maturation start of each address (timestamp).
    mapping(address => uint256) public maturingSince;

    error OnlyCore();
    error CannotSendTimeBackToTime();
    error CannotSendToThisToken();

    constructor(string memory name_, string memory symbol_) ERC20(name_, symbol_) {
        core = msg.sender;
    }

    /// @notice A unit is a unit: no decimals.
    function decimals() public pure override returns (uint8) {
        return 0;
    }

    function mint(address to, uint256 amount) external {
        if (msg.sender != core) revert OnlyCore();
        _mint(to, amount);
    }

    function burn(address from, uint256 amount) external {
        if (msg.sender != core) revert OnlyCore();
        _burn(from, amount);
    }

    /// @notice Restarts an address's maturation (called by the core after a faucet win).
    function restartMaturation(address who) external {
        if (msg.sender != core) revert OnlyCore();
        maturingSince[who] = block.timestamp;
    }

    function _update(address from, address to, uint256 value) internal override {
        if (to == core) revert CannotSendTimeBackToTime();
        if (to == address(this)) revert CannotSendToThisToken();
        uint256 balanceBefore = balanceOf(to);
        super._update(from, to, value);
        // The address starts holding the unit (balance was zero): its maturation starts now.
        // A transfer to oneself is not a new start.
        if (to != address(0) && from != to && value > 0 && balanceBefore == 0) {
            maturingSince[to] = block.timestamp;
        }
    }
}
