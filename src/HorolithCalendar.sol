// SPDX-License-Identifier: MIT
pragma solidity 0.8.26;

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
