// SPDX-License-Identifier: MIT
pragma solidity 0.8.26;

import {Horolith} from "../../src/Horolith.sol";
import {HorolithCalendar} from "../../src/HorolithCalendar.sol";

/// @dev TEST ONLY - exposes the calendar so it can be compared with a reference.
contract CalendarProbe {
    function jan1(uint256 y) external pure returns (uint256) {
        return HorolithCalendar.jan1(y);
    }

    function yearAndDay(uint256 t) external pure returns (uint256, uint256) {
        return HorolithCalendar.yearAndDay(t);
    }
}

/// @dev TEST ONLY - never deployed. Adds a function to mint units directly,
///      to test Months and Years without simulating years of mining.
contract HorolithHarness is Horolith {
    constructor(address creator_) Horolith(creator_, address(0), address(0)) {}

    function testMint(uint8 tier, address to, uint256 amount) external {
        _units[tier].mint(to, amount);
    }
}

/// @dev TEST ONLY - mimics the Uniswap v2 factory.
contract MockFactory {
    address public lastA;
    address public lastB;

    function createPair(address a, address b) external returns (address) {
        lastA = a;
        lastB = b;
        return address(0xBEEF);
    }
}
