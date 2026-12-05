// SPDX-License-Identifier: MIT
pragma solidity 0.8.26;

import {ERC20} from "@openzeppelin/contracts@5.1.0/token/ERC20/ERC20.sol";

/// @title HorolithCalendar
/// @notice Horolith protocol calendar, in UTC.
///         Every civil year has 360 public days, split into 12 months of 30 days,
///         like the ancient Egyptian calendar. The remaining days (5, or 6 in leap years)
///         are off-calendar days (called holidays in the code): they sit outside the protocol
///         year.
library HorolithCalendar {
    uint256 internal constant DAY = 86_400;
    uint256 internal constant PUBLIC_DAYS = 360;
    uint256 internal constant MONTH_DAYS = 30;

    /// @dev Number of days from 1970-01-01 to January 1st of `year`
    ///      (Howard Hinnant's days_from_civil algorithm, valid for year >= 1970).
    function daysFromJan1(uint256 year) internal pure returns (uint256) {
        uint256 y = year - 1; // the algorithm counts January in the previous year
        uint256 era = y / 400;
        uint256 yoe = y - era * 400;
        uint256 doy = 306; // (153 * 10 + 2) / 5 : January 1st
        uint256 doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
        return era * 146_097 + doe - 719_468;
    }

    /// @notice Timestamp of January 1st of `year`, at midnight UTC.
    function jan1(uint256 year) internal pure returns (uint256) {
        return daysFromJan1(year) * DAY;
    }

    /// @notice Civil year of a timestamp (Howard Hinnant's civil_from_days algorithm).
    function yearOf(uint256 t) internal pure returns (uint256 year) {
        uint256 z = t / DAY + 719_468;
        uint256 era = z / 146_097;
        uint256 doe = z - era * 146_097;
        uint256 yoe = (doe - doe / 1460 + doe / 36_524 - doe / 146_096) / 365;
        year = yoe + era * 400;
        uint256 doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
        uint256 mp = (5 * doy + 2) / 153;
        uint256 m = mp < 10 ? mp + 3 : mp - 9;
        if (m <= 2) year += 1;
    }

    /// @notice Civil year and day of the year (0 = January 1st).
    function yearAndDay(uint256 t) internal pure returns (uint256 year, uint256 dayOfYear) {
        year = yearOf(t);
        dayOfYear = t / DAY - daysFromJan1(year);
    }

    /// @notice True if second `t` falls on a public day (not a holiday).
    function isPublic(uint256 t) internal pure returns (bool) {
        (, uint256 d) = yearAndDay(t);
        return d < PUBLIC_DAYS;
    }

    /// @notice Start of the holidays of `year` (end of the protocol year).
    function holidayStart(uint256 year) internal pure returns (uint256) {
        return jan1(year) + PUBLIC_DAYS * DAY;
    }

    /// @notice Start of protocol month `month` (0 to 11) of `year`.
    function monthStart(uint256 year, uint256 month) internal pure returns (uint256) {
        return jan1(year) + month * MONTH_DAYS * DAY;
    }
}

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

interface IUniswapV2Factory {
    function createPair(address tokenA, address tokenB) external returns (address pair);
}

/// @title Horolith - Proof of Time
/// @notice Every second, a token is born. The first to catch it keeps it.
///         If no one catches it, it is lost forever.
///
///         RULES (all immutable, no admin):
///         1. Seconds faucet: one second per second. In each block, the first call to
///            `catchSeconds` receives that block's seconds (at most 2 on Base). Older seconds
///            that nobody caught will never be created (`SecondsLost`). Catching seconds is an
///            open race: the first transaction executed wins. A losing attempt does not revert.
///         2. Irreversible condensation: 60 Seconds = 1 Minute, 60 Minutes = 1 Hour,
///            24 Hours = 1 Day, 30 Days = 1 Month, 12 Months = 1 Year (a Horolith).
///         3. Pioneers: a tier opens the first time someone creates it from the tier right below.
///            After that, anyone can condense into it from any lower unit and mix units.
///            The pioneer is recorded forever.
///         4. Tier faucets: each open tier (Minute to Month) lights its own faucet, reserved to
///            its holders: 1 Minute per hour, 1 Hour per day, 1 Day per month, 1 Month per year.
///            This time is taken from the seconds faucet: no time is ever created.
///            Seconds are hunted, units are waited for: during the window of a release, mature
///            holders `participate`, at any moment and in any order. When the window closes, the
///            release goes to the candidate who has held the unit the longest. Winning restarts
///            maturation: the winner goes back to the end of the line. A winner who no longer
///            holds the unit when the release is paid loses it. No candidate: the release is lost.
///         5. Maturation: to take part, an address must have held a unit of that tier for at
///            least one period of that faucet. It starts when the address begins holding the unit
///            and restarts after each win. Receiving more units does not restart it. It never
///            restricts transfers.
///         6. The Year flows from no faucet: it can only be forged, during the off-calendar days
///            only, and only ONE Year in the whole world per civil year (UTC). The forger of each
///            year is recorded forever.
///         7. The founder's second: the last second of every minute (UTC, the one that closes
///            the minute) belongs to the creator, forever. That is one second in 60. It never
///            belongs to the seconds faucet and nobody has to catch it: it accrues on its own
///            and `payCreator` mints it, as Seconds, to the creator (anyone can call it).
///            Seconds 1 to 59 of each minute are for everyone.
///         8. Calendar: 360 public days per year (12 months of 30 days), then 5 off-calendar days
///            (6 in leap years), the only days when the Year can be forged. Apart from the
///            founder's second, the off-calendar days belong entirely to the seconds faucet.
///         9. One official market pair (hSEC/WETH) is recorded at creation. Nothing can stop other
///            markets from existing: this is the one the contract recognizes. The contract adds
///            no liquidity: liquidity belongs to whoever provides it.
contract Horolith {
    // ---------------------------------------------------------------------------------------
    // Tiers
    // ---------------------------------------------------------------------------------------
    uint8 public constant SECOND = 0;
    uint8 public constant MINUTE = 1;
    uint8 public constant HOUR = 2;
    uint8 public constant DAY = 3;
    uint8 public constant MONTH = 4;
    uint8 public constant YEAR = 5;

    /// @notice The founder's second: one second in every CREATOR_PERIOD belongs to the creator
    ///         (the last second of each minute, UTC).
    uint256 public constant CREATOR_PERIOD = 60;

    /// @dev In every 120-second window of a public day, 21 seconds are reserved for the open
    ///      upper faucets: [0,2) Minutes, [2,7) Hours, [7,11) Days, [11,21) Months.
    ///      That is exactly 60 s/hour, 3,600 s/day, 86,400 s/month and 2,592,000 s/year.
    uint256 internal constant SLOT_WINDOW = 120;

    HorolithUnit[6] internal _units;

    /// @notice Address that receives the founder's seconds. Fixed forever: if its keys are
    ///         lost, the future payments are lost too.
    address public immutable creator;
    /// @notice Launch time: no second exists before it.
    uint256 public immutable startTime;
    /// @notice The official market pair (hSEC/WETH), empty at launch. Zero if none was created.
    address public immutable officialPair;

    /// @notice Last second processed by the seconds faucet.
    uint256 public lastProcessedSecond;
    /// @notice Total time saved from loss, in seconds: everything ever minted by the faucets and
    ///         paid to the creator. Condensation does not change it. Invariant:
    ///         timeSaved == sum over tiers of totalSupply(tier) * unitSize(tier).
    uint256 public timeSaved;

    bool[6] internal _opened;
    uint256[6] internal _activationStart;
    address[6] internal _pioneer;
    uint256[6] internal _pioneerTime;

    /// @notice Current leader of a release: the oldest candidate so far, per tier and period.
    mapping(uint8 => mapping(uint256 => address)) public leaderOf;
    /// @notice Maturation start of that leader when they took part.
    mapping(uint8 => mapping(uint256 => uint256)) public leaderSince;
    /// @dev Per tier: periodId + 1 of the release waiting to be paid (0 = none).
    uint256[5] internal _pending;

    /// @notice Forger of the Year of each civil year (zero if none was forged).
    mapping(uint256 => address) public yearForger;
    /// @notice Last second up to which the founder's seconds have been paid.
    uint256 public creatorPaidUntil;

    event SecondsCaught(address indexed miner, uint256 amount, uint256 atSecond);
    /// @notice Seconds `fromSecond` to `toSecond` (inclusive) passed with nobody catching them:
    ///         those belonging to the seconds faucet will never exist. The founder's seconds
    ///         inside the range are not lost: see `payCreator`.
    event SecondsLost(uint256 fromSecond, uint256 toSecond);
    event Condensed(address indexed who, uint8 indexed tier, uint256 count);
    event TierOpened(uint8 indexed tier, address indexed pioneer, uint256 at, uint256 faucetActiveFrom);
    event YearForged(uint256 indexed civilYear, address indexed forger);
    event NewLeader(address indexed candidate, uint8 indexed tier, uint256 indexed periodId, uint256 holdingSince);
    event UnitCaught(address indexed miner, uint8 indexed tier, uint256 indexed periodId);
    event ReleaseLost(uint8 indexed tier, uint256 indexed periodId);
    event CreatorPaid(uint256 amount, uint256 upToSecond);

    error InvalidTier();
    error InvalidAmount();
    error WrongIngredients();
    error OneYearPerCivilYear();
    error ForgeClosed();
    error FaucetNotActive();
    error NoReleaseNow();
    error NotAHolder();
    error NotMatureYet();
    error NothingToPay();
    error ZeroAddress();

    constructor(address creator_, address uniswapV2Factory, address weth) {
        if (creator_ == address(0)) revert ZeroAddress();
        if (uniswapV2Factory != address(0) && weth == address(0)) revert ZeroAddress();
        creator = creator_;
        startTime = block.timestamp;
        lastProcessedSecond = block.timestamp - 1;
        creatorPaidUntil = block.timestamp - 1;

        _units[SECOND] = new HorolithUnit("Horolith Second", "hSEC");
        _units[MINUTE] = new HorolithUnit("Horolith Minute", "hMIN");
        _units[HOUR] = new HorolithUnit("Horolith Hour", "hHOUR");
        _units[DAY] = new HorolithUnit("Horolith Day", "hDAY");
        _units[MONTH] = new HorolithUnit("Horolith Month", "hMONTH");
        _units[YEAR] = new HorolithUnit("Horolith", "HORO");

        _opened[SECOND] = true;

        if (uniswapV2Factory != address(0)) {
            officialPair = IUniswapV2Factory(uniswapV2Factory).createPair(address(_units[SECOND]), weth);
        } else {
            officialPair = address(0);
        }
    }

    // =======================================================================================
    // 1. Seconds faucet
    // =======================================================================================

    /// @notice Catches the seconds of the current block. A lost attempt only costs the gas:
    ///         it does not revert, it simply returns 0.
    /// @return caught Number of seconds caught.
    function catchSeconds() external returns (uint256 caught) {
        uint256 t = block.timestamp;
        if (t <= lastProcessedSecond) return 0; // already caught in this block

        uint256 next = lastProcessedSecond + 1; // never before startTime
        uint256 from = t - 1; // this block's seconds: t-1 and t
        if (from < next) from = next;
        else if (from > next) emit SecondsLost(next, from - 1);

        for (uint256 s = from; s <= t; ++s) {
            if (_isSecondsFaucetSecond(s)) ++caught;
        }
        lastProcessedSecond = t;

        if (caught > 0) {
            timeSaved += caught;
            _units[SECOND].mint(msg.sender, caught);
            emit SecondsCaught(msg.sender, caught, t);
        }
    }

    // =======================================================================================
    // 2-3. Condensation and pioneers
    // =======================================================================================

    /// @notice Condenses lower units into `count` units of tier `tier`. Irreversible.
    /// @param tier Target tier (1 = Minute ... 5 = Year).
    /// @param count Number of units to create.
    /// @param ingredients Amount of each lower tier to burn (index 0 = Seconds ... 4 = Months).
    ///        While the tier is not open, only the tier right below is accepted, in the exact
    ///        ratio (e.g. 60 Minutes per Hour). Once open, any mix whose total equals exactly
    ///        `count` units is accepted.
    function condense(uint8 tier, uint256 count, uint256[5] calldata ingredients) external {
        if (tier == SECOND || tier > YEAR) revert InvalidTier();
        if (count == 0) revert InvalidAmount();

        bool opening = !_opened[tier];
        uint256 total;
        for (uint8 i = 0; i < 5; ++i) {
            uint256 amount = ingredients[i];
            if (amount == 0) continue;
            if (i >= tier) revert WrongIngredients();
            if (opening && i != tier - 1) revert WrongIngredients(); // the pioneer's strict path
            total += amount * unitSize(i);
        }
        if (total != count * unitSize(tier)) revert WrongIngredients();

        if (tier == YEAR) {
            if (count != 1) revert OneYearPerCivilYear();
            if (HorolithCalendar.isPublic(block.timestamp)) revert ForgeClosed(); // off-calendar days only
            uint256 civilYear = HorolithCalendar.yearOf(block.timestamp);
            if (yearForger[civilYear] != address(0)) revert OneYearPerCivilYear();
            yearForger[civilYear] = msg.sender;
            emit YearForged(civilYear, msg.sender);
        }

        for (uint8 i = 0; i < tier; ++i) {
            if (ingredients[i] > 0) _units[i].burn(msg.sender, ingredients[i]);
        }
        _units[tier].mint(msg.sender, count);
        emit Condensed(msg.sender, tier, count);

        if (opening) _openTier(tier);
    }

    function _openTier(uint8 tier) internal {
        _opened[tier] = true;
        _pioneer[tier] = msg.sender;
        _pioneerTime[tier] = block.timestamp;
        if (tier != YEAR) _activationStart[tier] = _nextPeriodStart(tier, block.timestamp);
        emit TierOpened(tier, msg.sender, block.timestamp, _activationStart[tier]);
    }

    // =======================================================================================
    // 4-5. Tier faucets: the line of seniority
    // =======================================================================================

    /// @notice Takes part in the release currently open at tier `tier`'s faucet
    ///         (1 Minute per hour, 1 Hour per day, 1 Day per month, 1 Month per year).
    ///         The caller becomes the leader if they have held the unit longer than the current
    ///         leader. Order and speed do not matter: only seniority does.
    ///         Also pays the previous release if its window is over.
    /// @return leading True if the caller is now the leader of this release.
    function participate(uint8 tier) external returns (bool leading) {
        if (tier == SECOND || tier >= YEAR) revert InvalidTier();
        if (!_opened[tier]) revert FaucetNotActive();

        (bool exists, uint256 periodId, uint256 periodStart) = currentRelease(tier);
        if (!exists) revert NoReleaseNow();
        if (_activationStart[tier] > periodStart) revert FaucetNotActive();

        HorolithUnit u = _units[tier];
        if (u.balanceOf(msg.sender) == 0) revert NotAHolder();
        uint256 since = u.maturingSince(msg.sender);
        if (block.timestamp - since < maturation(tier)) revert NotMatureYet();

        _settle(tier);
        if (u.maturingSince(msg.sender) != since) return false; // just won the previous release

        address leader = leaderOf[tier][periodId];
        if (leader != address(0) && since >= leaderSince[tier][periodId]) return false;

        leaderOf[tier][periodId] = msg.sender;
        leaderSince[tier][periodId] = since;
        _pending[tier] = periodId + 1;
        emit NewLeader(msg.sender, tier, periodId, since);
        return true;
    }

    /// @notice Pays the last release of tier `tier` to its leader once its window is over.
    ///         Anyone can call it; `participate` also does it automatically.
    /// @return paid True if a unit was paid.
    function settle(uint8 tier) external returns (bool paid) {
        if (tier == SECOND || tier >= YEAR) revert InvalidTier();
        return _settle(tier);
    }

    function _settle(uint8 tier) internal returns (bool paid) {
        uint256 pending = _pending[tier];
        if (pending == 0) return false;
        uint256 periodId = pending - 1;
        (bool exists, uint256 current,) = currentRelease(tier);
        if (exists && current == periodId) return false; // window still open

        _pending[tier] = 0;
        address winner = leaderOf[tier][periodId];
        HorolithUnit u = _units[tier];
        // The winner must still hold the unit, with the same seniority as when taking part.
        if (u.balanceOf(winner) == 0 || u.maturingSince(winner) != leaderSince[tier][periodId]) {
            emit ReleaseLost(tier, periodId);
            return false;
        }
        timeSaved += unitSize(tier);
        u.mint(winner, 1);
        u.restartMaturation(winner); // back to the end of the line
        emit UnitCaught(winner, tier, periodId);
        return true;
    }

    /// @notice The release currently open for candidates at tier `tier`'s faucet.
    ///         Each release is open during the period that follows the one that produced it.
    /// @return exists True if a release is inside its window.
    /// @return periodId Identifier of the release's period.
    /// @return periodStart Start of the period that produced the release.
    function currentRelease(uint8 tier) public view returns (bool exists, uint256 periodId, uint256 periodStart) {
        uint256 t = block.timestamp;
        if (tier == MINUTE) {
            if (t < 3600) return (false, 0, 0);
            periodId = (t - 3600) / 3600; // the hour that just ended
            periodStart = periodId * 3600;
            exists = HorolithCalendar.isPublic(periodStart);
        } else if (tier == HOUR) {
            if (t < 1 days) return (false, 0, 0);
            periodId = (t - 1 days) / 1 days; // the day that just ended
            periodStart = periodId * 1 days;
            exists = HorolithCalendar.isPublic(periodStart);
        } else if (tier == DAY) {
            uint256 ref = t - 30 days; // the protocol month that just ended
            if (!HorolithCalendar.isPublic(ref)) return (false, 0, 0);
            (uint256 y, uint256 d) = HorolithCalendar.yearAndDay(ref);
            uint256 m = d / HorolithCalendar.MONTH_DAYS;
            periodId = y * 12 + m;
            periodStart = HorolithCalendar.monthStart(y, m);
            exists = true;
        } else if (tier == MONTH) {
            uint256 y = HorolithCalendar.yearOf(t);
            // Last year's release stays open until this year's off-calendar days begin
            // (365 or 366 days, depending on last year's length).
            if (t < HorolithCalendar.holidayStart(y)) y -= 1;
            periodId = y;
            periodStart = HorolithCalendar.jan1(y);
            exists = true;
        } else {
            revert InvalidTier();
        }
    }

    // =======================================================================================
    // 7. The founder's second
    // =======================================================================================

    /// @notice Pays the creator the founder's seconds accrued since the last payment: one
    ///         Second for every minute that has closed since the launch. Anyone can call it;
    ///         the time always goes to the creator, and never more than what is due.
    /// @return amount Number of Seconds paid.
    function payCreator() external returns (uint256 amount) {
        amount = _creatorSecondsIn(creatorPaidUntil, block.timestamp);
        if (amount == 0) revert NothingToPay();
        creatorPaidUntil = block.timestamp;
        timeSaved += amount;
        _units[SECOND].mint(creator, amount);
        emit CreatorPaid(amount, block.timestamp);
    }

    /// @notice Founder's seconds accrued and not paid yet.
    function creatorDue() external view returns (uint256) {
        return _creatorSecondsIn(creatorPaidUntil, block.timestamp);
    }

    /// @dev Number of seconds `s` with `afterSecond < s <= upToSecond` that close a minute
    ///      (s % 60 == 59, that is (s + 1) % 60 == 0).
    function _creatorSecondsIn(uint256 afterSecond, uint256 upToSecond) internal pure returns (uint256) {
        return (upToSecond + 1) / CREATOR_PERIOD - (afterSecond + 1) / CREATOR_PERIOD;
    }

    // =======================================================================================
    // Views
    // =======================================================================================

    /// @notice Token address of a tier (0 = hSEC ... 5 = HORO).
    function unit(uint8 tier) external view returns (address) {
        if (tier > YEAR) revert InvalidTier();
        return address(_units[tier]);
    }

    /// @notice Tier state: open or not, pioneer, opening time, start of its faucet.
    function tierInfo(uint8 tier)
        external
        view
        returns (bool opened, address pioneer, uint256 openedAt, uint256 faucetActiveFrom)
    {
        if (tier > YEAR) revert InvalidTier();
        return (_opened[tier], _pioneer[tier], _pioneerTime[tier], _activationStart[tier]);
    }

    /// @notice The release of tier `tier` waiting to be paid, and its leader.
    function pendingRelease(uint8 tier)
        external
        view
        returns (bool exists, uint256 periodId, address leader, uint256 holdingSince)
    {
        if (tier == SECOND || tier >= YEAR) revert InvalidTier();
        uint256 pending = _pending[tier];
        if (pending == 0) return (false, 0, address(0), 0);
        periodId = pending - 1;
        return (true, periodId, leaderOf[tier][periodId], leaderSince[tier][periodId]);
    }

    /// @notice Time elapsed since launch, in seconds.
    function timeElapsed() external view returns (uint256) {
        return block.timestamp - startTime;
    }

    /// @notice True if `who` can currently take part at tier `tier`'s faucet.
    function isMature(uint8 tier, address who) external view returns (bool) {
        if (tier == SECOND || tier >= YEAR) return false;
        HorolithUnit u = _units[tier];
        return u.balanceOf(who) > 0 && block.timestamp - u.maturingSince(who) >= maturation(tier);
    }

    /// @notice Number of seconds contained in one unit of tier `tier`.
    function unitSize(uint8 tier) public pure returns (uint256) {
        if (tier == SECOND) return 1;
        if (tier == MINUTE) return 60;
        if (tier == HOUR) return 3600;
        if (tier == DAY) return 86_400;
        if (tier == MONTH) return 2_592_000;
        if (tier == YEAR) return 31_104_000;
        revert InvalidTier();
    }

    /// @notice Maturation required to take part at tier `tier`'s faucet: one faucet period.
    function maturation(uint8 tier) public pure returns (uint256) {
        if (tier == MINUTE) return 1 hours;
        if (tier == HOUR) return 1 days;
        if (tier == DAY) return 30 days;
        if (tier == MONTH) return 365 days;
        revert InvalidTier();
    }

    /// @notice True if second `s` belongs to the seconds faucet
    ///         (not to a tier faucet, nor to the founder's second).
    function isSecondsFaucetSecond(uint256 s) external view returns (bool) {
        return _isSecondsFaucetSecond(s);
    }

    // =======================================================================================
    // Internal
    // =======================================================================================

    function _isSecondsFaucetSecond(uint256 s) internal view returns (bool) {
        // The second that closes each minute is the founder's. It sits at position 59 or 119 of
        // a 120-second window, outside the slots reserved for the tier faucets (0 to 20).
        if (s % CREATOR_PERIOD == CREATOR_PERIOD - 1) return false;
        (, uint256 d) = HorolithCalendar.yearAndDay(s);
        if (d >= HorolithCalendar.PUBLIC_DAYS) return true; // off-calendar days: all for the seconds faucet
        uint256 w = s % SLOT_WINDOW;
        if (w < 2) return !_isActive(MINUTE, s);
        if (w < 7) return !_isActive(HOUR, s);
        if (w < 11) return !_isActive(DAY, s);
        if (w < 21) return !_isActive(MONTH, s);
        return true;
    }

    function _isActive(uint8 tier, uint256 s) internal view returns (bool) {
        uint256 from = _activationStart[tier];
        return from != 0 && s >= from;
    }

    /// @dev A tier faucet only starts at the beginning of the period after the opening,
    ///      so that each release matches one full period of reserved time.
    function _nextPeriodStart(uint8 tier, uint256 t) internal pure returns (uint256) {
        if (tier == MINUTE) return (t / 1 hours + 1) * 1 hours;
        if (tier == HOUR) return (t / 1 days + 1) * 1 days;
        if (tier == DAY) {
            (uint256 y, uint256 d) = HorolithCalendar.yearAndDay(t);
            if (d < HorolithCalendar.PUBLIC_DAYS) {
                uint256 m = d / HorolithCalendar.MONTH_DAYS;
                if (m < 11) return HorolithCalendar.monthStart(y, m + 1);
            }
            return HorolithCalendar.jan1(y + 1);
        }
        if (tier == MONTH) return HorolithCalendar.jan1(HorolithCalendar.yearOf(t) + 1);
        revert InvalidTier();
    }
}
