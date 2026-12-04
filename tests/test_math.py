"""Tests for math."""

from datetime import UTC, date, datetime, timedelta
import math
import zoneinfo

from custom_components.aio_energy_management.cheapest_hours.math import (
    ValueNotFound,
    _check_day_light_savings,
    _is_valid_data_length,
    calculate_non_sequential_cheapest_hours,
    calculate_sequential_cheapest_hours,
)
from custom_components.aio_energy_management.cheapest_hours.selection import (
    SelectionRules,
    select_slots,
)
from custom_components.aio_energy_management.enums import HourPriceType
from custom_components.aio_energy_management.exceptions import InvalidInput
from custom_components.aio_energy_management.models.hour_price import HourPrice
from freezegun import freeze_time
import numpy as np
import pytest

from homeassistant.util import dt as dt_util


@pytest.mark.parametrize("mtu", [15, 60])
def test_nordpool_official_fall_back_keeps_first_local_hour(mtu: int) -> None:
    """UTC-aligned prices for a 25-hour day must be usable as 24 local hours."""
    start = datetime(2026, 10, 24, 21, tzinfo=UTC)
    hours = [
        HourPrice(
            value=float(index),
            start=start + timedelta(minutes=index * mtu),
            type=HourPriceType.NORDPOOL_OFFICIAL,
        )
        for index in range(25 * 60 // mtu)
    ]

    result = _check_day_light_savings(hours, mtu=mtu)

    assert _is_valid_data_length(result, mtu)
    assert [item.start for item in result] == [
        item.start
        for item in hours
        if not (
            datetime(2026, 10, 25, 1, tzinfo=UTC)
            <= item.start
            < datetime(2026, 10, 25, 2, tzinfo=UTC)
        )
    ]


@pytest.fixture
def today_valid() -> list:
    """Fixture of today prices."""
    return [
        HourPrice(3.809, datetime.strptime("2025-01-02 00:00", "%Y-%m-%d %H:%M")),  # 0
        HourPrice(3.435, datetime.strptime("2025-01-02 01:00", "%Y-%m-%d %H:%M")),  # 1
        HourPrice(3.295, datetime.strptime("2025-01-02 02:00", "%Y-%m-%d %H:%M")),  # 2
        HourPrice(3.169, datetime.strptime("2025-01-02 03:00", "%Y-%m-%d %H:%M")),  # 3
        HourPrice(3.08, datetime.strptime("2025-01-02 04:00", "%Y-%m-%d %H:%M")),  # 4
        HourPrice(3.16, datetime.strptime("2025-01-02 05:00", "%Y-%m-%d %H:%M")),  # 5
        HourPrice(3.355, datetime.strptime("2025-01-02 06:00", "%Y-%m-%d %H:%M")),  # 6
        HourPrice(3.436, datetime.strptime("2025-01-02 07:00", "%Y-%m-%d %H:%M")),  # 7
        HourPrice(3.752, datetime.strptime("2025-01-02 08:00", "%Y-%m-%d %H:%M")),  # 8
        HourPrice(3.768, datetime.strptime("2025-01-02 09:00", "%Y-%m-%d %H:%M")),  # 9
        HourPrice(3.577, datetime.strptime("2025-01-02 10:00", "%Y-%m-%d %H:%M")),  # 10
        HourPrice(3.549, datetime.strptime("2025-01-02 11:00", "%Y-%m-%d %H:%M")),  # 11
        HourPrice(3.463, datetime.strptime("2025-01-02 12:00", "%Y-%m-%d %H:%M")),  # 12
        HourPrice(3.6, datetime.strptime("2025-01-02 13:00", "%Y-%m-%d %H:%M")),  # 13
        HourPrice(3.585, datetime.strptime("2025-01-02 14:00", "%Y-%m-%d %H:%M")),  # 14
        HourPrice(3.541, datetime.strptime("2025-01-02 15:00", "%Y-%m-%d %H:%M")),  # 15
        HourPrice(3.229, datetime.strptime("2025-01-02 16:00", "%Y-%m-%d %H:%M")),  # 16
        HourPrice(3.019, datetime.strptime("2025-01-02 17:00", "%Y-%m-%d %H:%M")),  # 17
        HourPrice(
            10.287, datetime.strptime("2025-01-02 18:00", "%Y-%m-%d %H:%M")
        ),  # 18 Expensive
        HourPrice(3.369, datetime.strptime("2025-01-02 19:00", "%Y-%m-%d %H:%M")),  # 19
        HourPrice(3.435, datetime.strptime("2025-01-02 20:00", "%Y-%m-%d %H:%M")),  # 20
        HourPrice(
            0.434, datetime.strptime("2025-01-02 21:00", "%Y-%m-%d %H:%M")
        ),  # 21, Cheap
        HourPrice(1.391, datetime.strptime("2025-01-02 22:00", "%Y-%m-%d %H:%M")),  # 22
        HourPrice(2.567, datetime.strptime("2025-01-02 23:00", "%Y-%m-%d %H:%M")),  # 23
    ]


@pytest.fixture
def today_valid2() -> list:
    """Fixture of today prices."""
    return [
        HourPrice(3.809, datetime.strptime("2025-01-02 00:00", "%Y-%m-%d %H:%M")),  # 0
        HourPrice(3.435, datetime.strptime("2025-01-02 01:00", "%Y-%m-%d %H:%M")),  # 1
        HourPrice(3.295, datetime.strptime("2025-01-02 02:00", "%Y-%m-%d %H:%M")),  # 2
        HourPrice(3.169, datetime.strptime("2025-01-02 03:00", "%Y-%m-%d %H:%M")),  # 3
        HourPrice(3.08, datetime.strptime("2025-01-02 04:00", "%Y-%m-%d %H:%M")),  # 4
        HourPrice(3.16, datetime.strptime("2025-01-02 05:00", "%Y-%m-%d %H:%M")),  # 5
        HourPrice(3.355, datetime.strptime("2025-01-02 06:00", "%Y-%m-%d %H:%M")),  # 6
        HourPrice(10.436, datetime.strptime("2025-01-02 07:00", "%Y-%m-%d %H:%M")),  # 7
        HourPrice(10.752, datetime.strptime("2025-01-02 08:00", "%Y-%m-%d %H:%M")),  # 8
        HourPrice(10.768, datetime.strptime("2025-01-02 09:00", "%Y-%m-%d %H:%M")),  # 9
        HourPrice(3.577, datetime.strptime("2025-01-02 10:00", "%Y-%m-%d %H:%M")),  # 10
        HourPrice(3.549, datetime.strptime("2025-01-02 11:00", "%Y-%m-%d %H:%M")),  # 11
        HourPrice(3.463, datetime.strptime("2025-01-02 12:00", "%Y-%m-%d %H:%M")),  # 12
        HourPrice(3.6, datetime.strptime("2025-01-02 13:00", "%Y-%m-%d %H:%M")),  # 13
        HourPrice(3.585, datetime.strptime("2025-01-02 14:00", "%Y-%m-%d %H:%M")),  # 14
        HourPrice(3.541, datetime.strptime("2025-01-02 15:00", "%Y-%m-%d %H:%M")),  # 15
        HourPrice(
            10.229, datetime.strptime("2025-01-02 16:00", "%Y-%m-%d %H:%M")
        ),  # 16
        HourPrice(
            10.019, datetime.strptime("2025-01-02 17:00", "%Y-%m-%d %H:%M")
        ),  # 17
        HourPrice(
            10.287, datetime.strptime("2025-01-02 18:00", "%Y-%m-%d %H:%M")
        ),  # 18 Expensive
        HourPrice(
            10.369, datetime.strptime("2025-01-02 19:00", "%Y-%m-%d %H:%M")
        ),  # 19
        HourPrice(
            10.435, datetime.strptime("2025-01-02 20:00", "%Y-%m-%d %H:%M")
        ),  # 20
        HourPrice(
            0.434, datetime.strptime("2025-01-02 21:00", "%Y-%m-%d %H:%M")
        ),  # 21, Cheap
        HourPrice(1.391, datetime.strptime("2025-01-02 22:00", "%Y-%m-%d %H:%M")),  # 22
        HourPrice(2.567, datetime.strptime("2025-01-02 23:00", "%Y-%m-%d %H:%M")),  # 23
    ]


@pytest.fixture
def tomorrow_valid() -> list:
    """Fixture of tomorrow prices."""
    return [
        HourPrice(3.482, datetime.strptime("2025-01-02 00:00", "%Y-%m-%d %H:%M")),  # 0
        HourPrice(2.461, datetime.strptime("2025-01-02 01:00", "%Y-%m-%d %H:%M")),  # 1
        HourPrice(2.967, datetime.strptime("2025-01-02 02:00", "%Y-%m-%d %H:%M")),  # 2
        HourPrice(2.859, datetime.strptime("2025-01-02 03:00", "%Y-%m-%d %H:%M")),  # 3
        HourPrice(3.063, datetime.strptime("2025-01-02 04:00", "%Y-%m-%d %H:%M")),  # 4
        HourPrice(3.249, datetime.strptime("2025-01-02 05:00", "%Y-%m-%d %H:%M")),  # 5
        HourPrice(3.582, datetime.strptime("2025-01-02 06:00", "%Y-%m-%d %H:%M")),  # 6
        HourPrice(4.149, datetime.strptime("2025-01-02 07:00", "%Y-%m-%d %H:%M")),  # 7
        HourPrice(4.382, datetime.strptime("2025-01-02 08:00", "%Y-%m-%d %H:%M")),  # 8
        HourPrice(4.505, datetime.strptime("2025-01-02 09:00", "%Y-%m-%d %H:%M")),  # 9
        HourPrice(
            1.547, datetime.strptime("2025-01-02 10:00", "%Y-%m-%d %H:%M")
        ),  # 10, Cheap
        HourPrice(
            25.874, datetime.strptime("2025-01-02 11:00", "%Y-%m-%d %H:%M")
        ),  # 11 Expensive
        HourPrice(
            1.851, datetime.strptime("2025-01-02 12:00", "%Y-%m-%d %H:%M")
        ),  # 12, Cheap
        HourPrice(
            1.71, datetime.strptime("2025-01-02 13:00", "%Y-%m-%d %H:%M")
        ),  # 13, Cheap
        HourPrice(
            4.774, datetime.strptime("2025-01-02 14:00", "%Y-%m-%d %H:%M")
        ),  # 14 # Expensive
        HourPrice(
            4.706, datetime.strptime("2025-01-02 15:00", "%Y-%m-%d %H:%M")
        ),  # 15 # Expensive
        HourPrice(4.598, datetime.strptime("2025-01-02 16:00", "%Y-%m-%d %H:%M")),  # 16
        HourPrice(4.551, datetime.strptime("2025-01-02 17:00", "%Y-%m-%d %H:%M")),  # 17
        HourPrice(4.463, datetime.strptime("2025-01-02 18:00", "%Y-%m-%d %H:%M")),  # 18
        HourPrice(4.551, datetime.strptime("2025-01-02 19:00", "%Y-%m-%d %H:%M")),  # 19
        HourPrice(4.46, datetime.strptime("2025-01-02 20:00", "%Y-%m-%d %H:%M")),  # 20
        HourPrice(4.397, datetime.strptime("2025-01-02 21:00", "%Y-%m-%d %H:%M")),  # 21
        HourPrice(4.345, datetime.strptime("2025-01-02 22:00", "%Y-%m-%d %H:%M")),  # 22
        HourPrice(4.175, datetime.strptime("2025-01-02 23:00", "%Y-%m-%d %H:%M")),  # 23
    ]


@freeze_time("2024-07-22 14:25+03:00")
def test_sequential_cheapest_hours(today_valid, tomorrow_valid) -> None:
    """Test sequential."""
    # Start of tomorrow
    result, expires_today_only = calculate_sequential_cheapest_hours(
        today_valid,
        tomorrow_valid,
        3,
        False,
        0,
        23,
    )
    assert expires_today_only is False
    lis: list = result.get("list")
    assert np.size(lis) == 1
    assert lis[0]["start"] == datetime(
        2024, 7, 23, 1, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert lis[0]["end"] == datetime(
        2024, 7, 23, 4, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert result["extra"]["mean_price"] == 2.762333333333333
    assert result["extra"]["min_price"] == 2.461
    assert result["extra"]["max_price"] == 2.967

    # Later tomorrow
    result, expires_today_only = calculate_sequential_cheapest_hours(
        today_valid,
        tomorrow_valid,
        3,
        False,
        11,
        20,
    )
    assert expires_today_only is False
    lis = result.get("list")
    assert np.size(lis) == 1
    assert lis[0]["start"] == datetime(
        2024, 7, 23, 12, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert lis[0]["end"] == datetime(
        2024, 7, 23, 15, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert result["extra"]["mean_price"] == 2.7783333333333338
    assert result["extra"]["min_price"] == 1.71
    assert result["extra"]["max_price"] == 4.774

    # Starting today
    result, expires_today_only = calculate_sequential_cheapest_hours(
        today_valid,
        tomorrow_valid,
        3,
        True,
        21,
        18,
    )
    assert expires_today_only is False
    lis = result.get("list")
    assert np.size(lis) == 1
    assert lis[0]["start"] == datetime(
        2024, 7, 22, 21, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert lis[0]["end"] == datetime(
        2024, 7, 23, 0, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert result["extra"]["mean_price"] == 1.4640000000000002
    assert result["extra"]["min_price"] == 0.434
    assert result["extra"]["max_price"] == 2.567


@freeze_time("2024-07-22 14:25+03:00")
def test_sequential_expensive_hours(today_valid, tomorrow_valid) -> None:
    """Test sequential."""
    # Tomorrow expensive
    result, expires_today_only = calculate_sequential_cheapest_hours(
        today_valid, tomorrow_valid, 3, False, 0, 23, inversed=True
    )
    assert expires_today_only is False
    lis: list = result.get("list")
    assert np.size(lis) == 1
    assert lis[0]["start"] == datetime(
        2024, 7, 23, 9, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert lis[0]["end"] == datetime(
        2024, 7, 23, 12, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert result["extra"]["mean_price"] == 10.642
    assert result["extra"]["min_price"] == 1.547
    assert result["extra"]["max_price"] == 25.874

    # Starting today expensive
    result, expires_today_only = calculate_sequential_cheapest_hours(
        today_valid, tomorrow_valid, 3, True, 21, 8, inversed=True
    )
    assert expires_today_only is False
    lis: list = result.get("list")
    assert np.size(lis) == 1
    assert lis[0]["start"] == datetime(
        2024, 7, 23, 6, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert lis[0]["end"] == datetime(
        2024, 7, 23, 9, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert result["extra"]["mean_price"] == 4.0376666666666665
    assert result["extra"]["min_price"] == 3.582
    assert result["extra"]["max_price"] == 4.382


@freeze_time("2024-07-22 14:25+03:00")
def test_non_sequential_cheapest_hours(today_valid, tomorrow_valid) -> None:
    """Test non-sequential."""
    last_hour = 18
    result, expires_today_only = calculate_non_sequential_cheapest_hours(
        today_valid, tomorrow_valid, 3, False, 0, last_hour
    )
    assert expires_today_only is False
    lis: list = result.get("list")
    assert np.size(lis) == 2
    assert lis[0]["start"] == datetime(
        2024, 7, 23, 10, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert lis[0]["end"] == datetime(
        2024, 7, 23, 11, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )

    assert lis[1]["start"] == datetime(
        2024, 7, 23, 12, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert lis[1]["end"] == datetime(
        2024, 7, 23, 14, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert result["extra"]["mean_price"] == 1.7026666666666666
    assert result["extra"]["min_price"] == 1.547
    assert result["extra"]["max_price"] == 1.851


@freeze_time("2024-07-22 14:25+03:00")
def test_non_sequential_expensive_hours(today_valid, tomorrow_valid) -> None:
    """Test non-sequential."""
    # Tomorrow
    result, expires_today_only = calculate_non_sequential_cheapest_hours(
        today_valid, tomorrow_valid, 3, False, 0, 18, inversed=True
    )
    assert expires_today_only is False

    lis: list = result.get("list")
    assert np.size(lis) == 2
    assert lis[0]["start"] == datetime(
        2024, 7, 23, 11, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert lis[0]["end"] == datetime(
        2024, 7, 23, 12, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )

    assert lis[1]["start"] == datetime(
        2024, 7, 23, 14, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert lis[1]["end"] == datetime(
        2024, 7, 23, 16, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert result["extra"]["mean_price"] == 11.784666666666666
    assert result["extra"]["min_price"] == 4.706
    assert result["extra"]["max_price"] == 25.874

    # Also today
    result, expires_today_only = calculate_non_sequential_cheapest_hours(
        today_valid, tomorrow_valid, 3, True, 18, 6, inversed=True
    )
    assert expires_today_only is False
    lis = result.get("list")
    assert np.size(lis) == 3
    assert lis[0]["start"] == datetime(
        2024, 7, 22, 18, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert lis[0]["end"] == datetime(
        2024, 7, 22, 19, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )

    assert lis[1]["start"] == datetime(
        2024, 7, 23, 0, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert lis[1]["end"] == datetime(
        2024, 7, 23, 1, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )

    assert lis[2]["start"] == datetime(
        2024, 7, 23, 6, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert lis[2]["end"] == datetime(
        2024, 7, 23, 7, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert result["extra"]["mean_price"] == 5.783666666666666
    assert result["extra"]["min_price"] == 3.482
    assert result["extra"]["max_price"] == 10.287


def test_invalid_input(today_valid, tomorrow_valid) -> None:
    """Tests invalid input."""
    with pytest.raises(InvalidInput):  # non-sequential, >24h
        calculate_non_sequential_cheapest_hours(
            today_valid, tomorrow_valid, 25, False, 0, 17
        )
    with pytest.raises(InvalidInput):  # sequential, >24h
        calculate_sequential_cheapest_hours(
            today_valid, tomorrow_valid, 25, False, 0, 17
        )
    with pytest.raises(InvalidInput):
        calculate_non_sequential_cheapest_hours(
            today_valid, tomorrow_valid, 2, True, 21, 22
        )
    with pytest.raises(InvalidInput):
        calculate_sequential_cheapest_hours(
            today_valid, tomorrow_valid, 2, True, 21, 22
        )
    with pytest.raises(InvalidInput):
        calculate_non_sequential_cheapest_hours(
            today_valid, tomorrow_valid, 2, False, 22, 21
        )
    with pytest.raises(InvalidInput):
        calculate_sequential_cheapest_hours(
            today_valid, tomorrow_valid, 2, False, 22, 21
        )


@freeze_time("2024-07-22 14:25+03:00")
def test_non_sequential_cheapest_hours_max_price(today_valid, tomorrow_valid) -> None:
    """Test non-sequential with max price."""
    # Start of tomorrow
    result, expires_today_only = calculate_non_sequential_cheapest_hours(
        today_valid, tomorrow_valid, 10, False, 0, 23, price_limit=2.0
    )
    assert expires_today_only is False
    lis: list = result.get("list")

    # Should only find three items in two slots (10, 12, 13)
    assert np.size(lis) == 2

    assert lis[0]["start"] == datetime(
        2024, 7, 23, 10, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert lis[0]["end"] == datetime(
        2024, 7, 23, 11, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )

    assert lis[1]["start"] == datetime(
        2024, 7, 23, 12, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert lis[1]["end"] == datetime(
        2024, 7, 23, 14, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert result["extra"]["mean_price"] == 1.7026666666666666
    assert result["extra"]["min_price"] == 1.547
    assert result["extra"]["max_price"] == 1.851

    # Test with zero values found as max_price set to very very low
    result, expires_today_only = calculate_non_sequential_cheapest_hours(
        today_valid, tomorrow_valid, 10, False, 0, 23, price_limit=0.1
    )
    assert expires_today_only is False
    lis = result.get("list")
    assert np.size(lis) == 0
    assert result["extra"]["mean_price"] is None
    assert result["extra"]["min_price"] is None
    assert result["extra"]["max_price"] is None

    # A price_limit of 0 is a valid limit too: all prices are above it
    result, _ = calculate_non_sequential_cheapest_hours(
        today_valid, tomorrow_valid, 10, False, 0, 23, price_limit=0.0
    )
    assert np.size(result.get("list")) == 0


@freeze_time("2024-07-22 14:25+03:00")
def test_non_sequential_cheapest_hours_min_price(today_valid, tomorrow_valid) -> None:
    """Test non-sequential with max price."""
    # Start of tomorrow
    result, expires_today_only = calculate_non_sequential_cheapest_hours(
        today_valid, tomorrow_valid, 10, False, 0, 23, inversed=True, price_limit=4.75
    )
    assert expires_today_only is False
    lis: list = result.get("list")

    # Should only find two items (11, 14)
    assert np.size(lis) == 2

    assert lis[0]["start"] == datetime(
        2024, 7, 23, 11, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert lis[0]["end"] == datetime(
        2024, 7, 23, 12, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )

    assert lis[1]["start"] == datetime(
        2024, 7, 23, 14, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert lis[1]["end"] == datetime(
        2024, 7, 23, 15, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert result["extra"]["mean_price"] == 15.324
    assert result["extra"]["min_price"] == 4.774
    assert result["extra"]["max_price"] == 25.874

    # Test with zero values found as min_price set to very very low
    result, expires_today_only = calculate_non_sequential_cheapest_hours(
        today_valid, tomorrow_valid, 10, False, 0, 23, inversed=True, price_limit=28
    )
    assert expires_today_only is False
    lis = result.get("list")
    assert np.size(lis) == 0
    assert result["extra"]["mean_price"] is None
    assert result["extra"]["min_price"] is None
    assert result["extra"]["max_price"] is None


@freeze_time("2024-07-22 14:25+03:00")
def test_sequential_cheapest_hours_price_limit(today_valid, tomorrow_valid) -> None:
    """Test sequential with price_limit."""
    # price_limit is a hard per-slot bound (deliberate change from the legacy
    # block-mean check): with a limit of 2.0 no contiguous run of 10 slots
    # exists, so nothing is selected.
    result, expires_today_only = calculate_sequential_cheapest_hours(
        today_valid, tomorrow_valid, 10, False, 0, 23, price_limit=2.0
    )
    assert expires_today_only is False
    assert result["list"] == []
    assert result["extra"]["mean_price"] is None
    assert result["extra"]["max_price"] is None
    assert result["extra"]["min_price"] is None

    # Every 10-slot block contains a price above 4.0; the cheapest block
    # (01:00-11:00, mean ~3.276) has a max of 4.505, so a limit of 4.6 admits
    # it as a single contiguous item.
    result, expires_today_only = calculate_sequential_cheapest_hours(
        today_valid, tomorrow_valid, 10, False, 0, 23, price_limit=4.6
    )
    assert expires_today_only is False
    assert len(result["list"]) == 1
    assert result["extra"]["mean_price"] is not None


@freeze_time("2024-07-22 14:25+03:00")
def test_non_sequential_add_flexible_stops_at_limit(
    today_valid, tomorrow_valid
) -> None:
    """Flexible slots extend the base until a slot exceeds the price limit.

    Base 2 cheapest tomorrow slots are 10 (1.547) and 13 (1.71). The next
    cheapest is 12 (1.851) which is below 1.9 so it is added; the following
    candidate (2.461) exceeds the limit so extension stops. The result is the
    same set of slots as requesting 3 fixed slots (10, 12, 13).
    """
    result, expires_today_only = calculate_non_sequential_cheapest_hours(
        today_valid,
        tomorrow_valid,
        2,
        False,
        0,
        23,
        max_number_of_slots=5,
        flexible_price_limit=1.9,
    )
    assert expires_today_only is False
    lis: list = result.get("list")
    assert np.size(lis) == 2
    assert lis[0]["start"] == datetime(
        2024, 7, 23, 10, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert lis[0]["end"] == datetime(
        2024, 7, 23, 11, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert lis[1]["start"] == datetime(
        2024, 7, 23, 12, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert lis[1]["end"] == datetime(
        2024, 7, 23, 14, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert result["extra"]["mean_price"] == 1.7026666666666666
    assert result["extra"]["min_price"] == 1.547
    assert result["extra"]["max_price"] == 1.851


@freeze_time("2024-07-22 14:25+03:00")
def test_non_sequential_add_flexible_caps_total_slots(
    today_valid, tomorrow_valid
) -> None:
    """max_number_of_slots is the total number of slots, base slots included."""
    result, expires_today_only = calculate_non_sequential_cheapest_hours(
        today_valid,
        tomorrow_valid,
        2,
        False,
        0,
        23,
        max_number_of_slots=4,
        flexible_price_limit=3.0,
    )
    assert expires_today_only is False
    lis: list = result.get("list")
    # Base 2 cheapest: 10 (1.547), 13 (1.71). Extra slots within 3.0 are added
    # until 4 slots in total: 12 (1.851), 1 (2.461). Hours 3 (2.859) and
    # 2 (2.967) are within the limit too but exceed the total. Hour 1 and hour 10
    # stand alone, and hours 12-13 merge into one item.
    assert np.size(lis) == 3
    assert lis[0]["start"] == datetime(
        2024, 7, 23, 1, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert lis[0]["end"] == datetime(
        2024, 7, 23, 2, 0, tzinfo=zoneinfo.ZoneInfo(key="Europe/Helsinki")
    )
    assert result["extra"]["min_price"] == 1.547
    assert result["extra"]["max_price"] == 2.461


@freeze_time("2024-07-22 14:25+03:00")
def test_non_sequential_add_flexible_base_slots_ignore_flexible_limit(
    today_valid, tomorrow_valid
) -> None:
    """Base slots are always kept (subject only to price_limit), not the flexible limit."""
    result, expires_today_only = calculate_non_sequential_cheapest_hours(
        today_valid,
        tomorrow_valid,
        2,
        False,
        0,
        23,
        price_limit=2.0,
        max_number_of_slots=5,
        flexible_price_limit=1.6,
    )
    assert expires_today_only is False
    lis: list = result.get("list")
    # Base 10 (1.547) and 13 (1.71) are kept even though 13 exceeds the flexible
    # limit of 1.6; no extra slot is added since 12 (1.851) exceeds it too.
    assert np.size(lis) == 2
    assert result["extra"]["min_price"] == 1.547
    assert result["extra"]["max_price"] == 1.71


@freeze_time("2024-07-22 14:25+03:00")
def test_non_sequential_add_flexible_inversed(today_valid, tomorrow_valid) -> None:
    """Flexible extension works for inversed (expensive) calculation."""
    result, expires_today_only = calculate_non_sequential_cheapest_hours(
        today_valid,
        tomorrow_valid,
        2,
        False,
        0,
        23,
        inversed=True,
        max_number_of_slots=5,
        flexible_price_limit=4.6,
    )
    assert expires_today_only is False
    # Base 11 (25.874), 14 (4.774); extra 15 (4.706) is >= 4.6 so added; the
    # next candidate 16 (4.598) is below 4.6 so extension stops.
    assert result["extra"]["mean_price"] == 11.784666666666666
    assert result["extra"]["min_price"] == 4.706
    assert result["extra"]["max_price"] == 25.874


@freeze_time("2024-07-22 14:25+03:00")
def test_non_sequential_add_flexible_noop_without_both_params(
    today_valid, tomorrow_valid
) -> None:
    """Without both max and flexible price limit the base slots are returned."""
    base, base_expires_today_only = calculate_non_sequential_cheapest_hours(
        today_valid, tomorrow_valid, 2, False, 0, 23
    )
    only_max, only_max_expires_today_only = calculate_non_sequential_cheapest_hours(
        today_valid, tomorrow_valid, 2, False, 0, 23, max_number_of_slots=5
    )
    only_limit, only_limit_expires_today_only = calculate_non_sequential_cheapest_hours(
        today_valid,
        tomorrow_valid,
        2,
        False,
        0,
        23,
        flexible_price_limit=1.9,
    )
    assert base_expires_today_only is False
    assert only_max_expires_today_only is False
    assert only_limit_expires_today_only is False
    assert only_max["list"] == base["list"]
    assert only_limit["list"] == base["list"]


@freeze_time("2024-07-22 14:25+03:00")
def test_non_sequential_add_flexible_max_smaller_than_base(
    today_valid, tomorrow_valid, caplog: pytest.LogCaptureFixture
) -> None:
    """max_number_of_slots below number_of_slots is raised to number_of_slots."""
    base, base_expires_today_only = calculate_non_sequential_cheapest_hours(
        today_valid, tomorrow_valid, 3, False, 0, 23
    )
    result, expires_today_only = calculate_non_sequential_cheapest_hours(
        today_valid,
        tomorrow_valid,
        3,
        False,
        0,
        23,
        max_number_of_slots=2,
        flexible_price_limit=10.0,
    )
    assert base_expires_today_only is False
    assert expires_today_only is False
    # Only the base 3 slots (10, 12, 13) are kept; no extra slot is added.
    assert result["list"] == base["list"]
    assert result["extra"] == base["extra"]
    assert (
        "max_number_of_slots (2) is less than number_of_slots (3), "
        "using 3 as max_number_of_slots"
    ) in caplog.text


def test_non_sequential_add_flexible_invalid_max(today_valid, tomorrow_valid) -> None:
    """max_number_of_slots above the MTU cap is rejected."""
    with pytest.raises(InvalidInput):
        calculate_non_sequential_cheapest_hours(
            today_valid,
            tomorrow_valid,
            2,
            False,
            0,
            23,
            max_number_of_slots=25,
            flexible_price_limit=1.0,
        )


@freeze_time("2024-07-22 14:25+03:00")
@pytest.mark.parametrize(
    "number_of_slots, min_seq_slots, max_number_of_slots, flexible_price_limit",
    [
        # 1. Base of 2 slots, min_seq_slots = 2, extended with flexible slots up to limit 3.0
        pytest.param(
            2,
            2,
            2,
            3.0,
            id="flexible_slots_respect_min_seq_2",
        ),
        # 2. Base of 3 slots, min_seq_slots = 3, with extra flexible extension
        pytest.param(
            3,
            3,
            3,
            3.0,
            id="flexible_slots_respect_min_seq_3",
        ),
    ],
)
def test_non_sequential_flexible_slots_respect_min_seq(
    today_valid,
    tomorrow_valid,
    number_of_slots: int,
    min_seq_slots: int,
    max_number_of_slots: int,
    flexible_price_limit: float,
) -> None:
    """Test that flexible slot configurations maintain min_seq_slots rules."""
    result, expires_today_only = calculate_non_sequential_cheapest_hours(
        today=today_valid,
        tomorrow=tomorrow_valid,
        number_of_slots=number_of_slots,
        starting_today=False,
        first_hour=0,
        last_hour=23,
        min_seq_slots=min_seq_slots,
        max_number_of_slots=max_number_of_slots,
        flexible_price_limit=flexible_price_limit,
    )

    assert expires_today_only is False
    assert isinstance(result, dict)
    assert "list" in result
    assert "extra" in result

    lis: list = result.get("list")
    assert len(lis) > 0

    # Verify that EACH returned block strictly complies with the min_seq_slots rule
    for seq_slots in lis:
        duration_minutes = (seq_slots["end"] - seq_slots["start"]).total_seconds() / 60
        slots_count = int(duration_minutes / 60)
        assert slots_count >= min_seq_slots


@freeze_time("2024-07-22 14:25+03:00")
@pytest.mark.parametrize(
    "number_of_slots, number_of_blocks, max_number_of_slots, flexible_price_limit, expected_blocks",
    [
        # 1. Base of 2 slots, max 4 slots, 2 blocks -> Total selected slots get divided into 2 blocks
        pytest.param(
            2,
            2,
            4,
            3.0,
            2,
            id="flexible_slots_respect_number_of_blocks_2",
        ),
        # 2. Base of 3 slots, max 9 slots, 3 blocks -> Only 2 blocks of 3 can be
        # filled with slots within the flexible limit (4.0); the flexible limit
        # is a hard constraint, so the block count degrades gracefully.
        pytest.param(
            3,
            3,
            9,
            4.0,
            2,
            id="flexible_slots_respect_number_of_blocks_3",
        ),
    ],
)
def test_non_sequential_flexible_slots_respect_number_of_blocks(
    today_valid,
    tomorrow_valid,
    number_of_slots: int,
    number_of_blocks: int,
    max_number_of_slots: int,
    flexible_price_limit: float,
    expected_blocks: int,
) -> None:
    """Test that flexible slot configurations respect number_of_blocks."""
    result, expires_today_only = calculate_non_sequential_cheapest_hours(
        today=today_valid,
        tomorrow=tomorrow_valid,
        number_of_slots=number_of_slots,
        starting_today=False,
        first_hour=0,
        last_hour=23,
        number_of_blocks=number_of_blocks,
        max_number_of_slots=max_number_of_slots,
        flexible_price_limit=flexible_price_limit,
    )

    assert expires_today_only is False
    assert isinstance(result, dict)
    assert "list" in result
    assert "extra" in result

    blocks: list = result.get("list")
    assert len(blocks) > 0

    # Verify that the total number of combined blocks matches the expected number of blocks
    assert len(blocks) == expected_blocks

    # Every block must respect the derived block size bounds
    total = max_number_of_slots
    effective_blocks = min(number_of_blocks, total)
    min_seq = max(1, total // effective_blocks)
    max_seq = max(min_seq, math.ceil(total / effective_blocks))
    for seq_slots in blocks:
        slots_count = int(
            (seq_slots["end"] - seq_slots["start"]).total_seconds() / 60 / 60
        )
        assert min_seq <= slots_count <= max_seq


@freeze_time("2024-07-22 14:25+03:00")
@pytest.mark.parametrize(
    "number_of_slots, inversed, kwargs, custom_prices, expected_ranges",
    [
        # 1. Core delta: maximum hours within (min_price + delta)
        pytest.param(
            2,
            False,
            {"max_number_of_slots": 5, "max_price_delta": 0.31},
            None,
            [("10:00", "11:00"), ("12:00", "14:00")],
            id="stops_at_delta",
        ),
        # 2. Inverted delta: selects hours within (max price - delta)
        pytest.param(
            2,
            True,
            {"max_number_of_slots": 5, "max_price_delta": 21.2},
            None,
            [("11:00", "12:00"), ("14:00", "16:00")],
            id="inversed_delta",
        ),
        # 3. Priority: if someone provides both, flexible_price_limit must take precedence.
        pytest.param(
            2,
            False,
            {
                "max_number_of_slots": 5,
                "flexible_price_limit": 1.9,
                "max_price_delta": 100.0,
            },
            None,
            [("10:00", "11:00"), ("12:00", "14:00")],
            id="fixed_limit_precedence",
        ),
        # 4. Float tolerance: checks PRICE_DELTA_TOLERANCE at the exact boundary.
        pytest.param(
            1,
            False,
            {"max_number_of_slots": 5, "max_price_delta": 0.1},
            (5.0, {4: 0.7, 8: 0.8}),
            [("04:00", "05:00"), ("08:00", "09:00")],
            id="boundary_float_tolerance",
        ),
    ],
)
def test_max_price_delta_scenarios(
    today_valid,
    tomorrow_valid,
    number_of_slots: int,
    inversed: bool,
    kwargs: dict,
    custom_prices: tuple[float, dict] | None,
    expected_ranges: list[tuple[str, str]],
) -> None:
    """Test max_price_delta extension of non-sequential slots."""
    if custom_prices is not None:
        default, overrides = custom_prices
        tomorrow_valid = [
            HourPrice(overrides.get(hour, default), p.start)
            for hour, p in enumerate(tomorrow_valid)
        ]

    result, expires_today_only = calculate_non_sequential_cheapest_hours(
        today=today_valid,
        tomorrow=tomorrow_valid,
        number_of_slots=number_of_slots,
        starting_today=False,
        first_hour=0,
        last_hour=23,
        inversed=inversed,
        **kwargs,
    )

    actual_ranges = [
        (item["start"].strftime("%H:%M"), item["end"].strftime("%H:%M"))
        for item in result["list"]
    ]
    assert expires_today_only is False
    assert actual_ranges == expected_ranges


@freeze_time("2024-07-22 14:25+03:00")
@pytest.mark.parametrize(
    "number_of_slots, inversed, kwargs, expected_range",
    [
        # Base block 01-04 (2.461, 2.967, 2.859). Neighbours 04 (3.063) and
        # 05 (3.249) are added; 00 (3.482) and 06 (3.582) exceed the limit.
        pytest.param(
            3,
            False,
            {"max_number_of_slots": 8, "flexible_price_limit": 3.3},
            ("01:00", "06:00"),
            id="grows_right_until_limit",
        ),
        # With a higher limit 00 (3.482) is added too, the block then hits the
        # start of the window and 06 (3.582) still exceeds the limit.
        pytest.param(
            3,
            False,
            {"max_number_of_slots": 8, "flexible_price_limit": 3.5},
            ("00:00", "06:00"),
            id="grows_left_and_stops_at_window_start",
        ),
        # max_number_of_slots caps the block at 4 slots in total (1 extra).
        pytest.param(
            3,
            False,
            {"max_number_of_slots": 4, "flexible_price_limit": 10.0},
            ("01:00", "05:00"),
            id="capped_by_max_number_of_slots",
        ),
        # Limit = cheapest price in window (1.547) + 1.6 = 3.147: only 04 (3.063).
        pytest.param(
            3,
            False,
            {"max_number_of_slots": 8, "max_price_delta": 1.6},
            ("01:00", "05:00"),
            id="max_price_delta",
        ),
        # Without a limit there is nothing to extend.
        pytest.param(
            3,
            False,
            {"max_number_of_slots": 8},
            ("01:00", "04:00"),
            id="noop_without_limit",
        ),
        # Inversed base block 11-13 (25.874, 1.851). Neighbour 13 (1.71) is
        # preferred over 10 (1.547), then 14 (4.774), after which the cap is hit.
        pytest.param(
            2,
            True,
            {"max_number_of_slots": 4, "flexible_price_limit": 1.6},
            ("11:00", "15:00"),
            id="inversed",
        ),
    ],
)
def test_sequential_add_flexible(
    today_valid,
    tomorrow_valid,
    number_of_slots: int,
    inversed: bool,
    kwargs: dict,
    expected_range: tuple[str, str],
) -> None:
    """Flexible slots grow the sequential block at its edges."""
    result, expires_today_only = calculate_sequential_cheapest_hours(
        today_valid,
        tomorrow_valid,
        number_of_slots,
        False,
        0,
        23,
        inversed=inversed,
        **kwargs,
    )
    assert expires_today_only is False
    assert len(result["list"]) == 1
    item = result["list"][0]
    assert (
        item["start"].strftime("%H:%M"),
        item["end"].strftime("%H:%M"),
    ) == expected_range


@freeze_time("2024-07-22 14:25+03:00")
def test_sequential_add_flexible_extra_prices(today_valid, tomorrow_valid) -> None:
    """Mean, min and max price are calculated over the extended block."""
    result, _ = calculate_sequential_cheapest_hours(
        today_valid,
        tomorrow_valid,
        2,
        False,
        0,
        23,
        inversed=True,
        max_number_of_slots=4,
        flexible_price_limit=1.6,
    )
    # Block 11-15: 25.874, 1.851, 1.71, 4.774
    assert result["extra"]["mean_price"] == pytest.approx(8.55225)
    assert result["extra"]["min_price"] == 1.71
    assert result["extra"]["max_price"] == 25.874


@freeze_time("2024-07-22 14:25+03:00")
def test_sequential_add_flexible_max_smaller_than_base(
    today_valid, tomorrow_valid, caplog: pytest.LogCaptureFixture
) -> None:
    """max_number_of_slots below number_of_slots is raised to number_of_slots."""
    base, base_expires_today_only = calculate_sequential_cheapest_hours(
        today_valid, tomorrow_valid, 3, False, 0, 23
    )
    result, expires_today_only = calculate_sequential_cheapest_hours(
        today_valid,
        tomorrow_valid,
        3,
        False,
        0,
        23,
        max_number_of_slots=2,
        flexible_price_limit=10.0,
    )
    assert base_expires_today_only is False
    assert expires_today_only is False
    # Only the base block 01-04 is kept; it is not extended.
    assert result["list"] == base["list"]
    assert result["extra"] == base["extra"]
    assert (
        "max_number_of_slots (2) is less than number_of_slots (3), "
        "using 3 as max_number_of_slots"
    ) in caplog.text


@freeze_time("2024-07-22 14:25+03:00")
def test_sequential_add_flexible_price_limit_per_slot(
    today_valid, tomorrow_valid
) -> None:
    """The regular price_limit binds every slot, flexible or not."""
    # With a limit of 2.7 no contiguous block of three allowed slots exists
    # (only hour 01 is below it), so nothing is selected at all.
    result, _ = calculate_sequential_cheapest_hours(
        today_valid,
        tomorrow_valid,
        3,
        False,
        0,
        23,
        price_limit=2.7,
        max_number_of_slots=8,
        flexible_price_limit=10.0,
    )
    assert result["list"] == []
    assert result["extra"]["mean_price"] is None


def test_sequential_add_flexible_invalid_max(today_valid, tomorrow_valid) -> None:
    """max_number_of_slots above the MTU cap is rejected."""
    with pytest.raises(InvalidInput):
        calculate_sequential_cheapest_hours(
            today_valid,
            tomorrow_valid,
            2,
            False,
            0,
            23,
            max_number_of_slots=25,
            flexible_price_limit=1.0,
        )


@freeze_time("2024-07-22 14:25+03:00")
def test_sequential_expensive_hours_price_limit(today_valid, tomorrow_valid) -> None:
    """Test sequential with inversed=True and price_limit."""
    # price_limit is a hard per-slot bound (deliberate change from the legacy
    # block-mean check): with inversed=True slots must be priced at or above
    # the limit, and no 10-slot block has every price >= 7.0.
    result, expires_today_only = calculate_sequential_cheapest_hours(
        today_valid, tomorrow_valid, 10, False, 0, 23, inversed=True, price_limit=7.0
    )
    assert expires_today_only is False
    assert result["list"] == []
    assert result["extra"]["mean_price"] is None
    assert result["extra"]["max_price"] is None
    assert result["extra"]["min_price"] is None

    # The most expensive 10-slot block (14:00-00:00, mean ~6.154) has a min of
    # 4.175, so a limit of 4.1 admits it as a single contiguous item.
    result, expires_today_only = calculate_sequential_cheapest_hours(
        today_valid, tomorrow_valid, 10, False, 0, 23, inversed=True, price_limit=4.1
    )
    assert expires_today_only is False
    assert len(result["list"]) == 1
    assert result["extra"]["mean_price"] is not None


@freeze_time("2024-07-22 14:25+03:00")
@pytest.mark.parametrize(
    "first_hour, last_hour, starting_today, pass_tomorrow, expect_raise, test_id",
    [
        # CONFIGURATION 1: Regular window during day, no overnight hours
        (7, 19, False, True, False, "time_window_with_tomorrow"),
        (7, 19, False, False, False, "time_window_without_tomorrow"),
        # CONFIGURATION 2: Regular window during day, with overnight hours
        (22, 21, True, True, False, "overnight_window_with_tomorrow"),
        (22, 21, True, False, True, "overnight_window_without_tomorrow_must_fail"),
        # CONFIGURATION 3: Overnight window starting at the last hour of today
        (23, 22, True, True, False, "overnight_window_23_to_22_with_tomorrow"),
        (
            23,
            22,
            True,
            False,
            True,
            "overnight_window_23_to_22_without_tomorrow_must_fail",
        ),
    ],
)
def test_cheapest_hours_scenarios(
    today_valid,
    tomorrow_valid,
    first_hour,
    last_hour,
    starting_today,
    pass_tomorrow,
    expect_raise,
    test_id,
) -> None:
    """Test combinations of regular and overnight window with and without tomorrow prices."""

    tomorrow_data = tomorrow_valid if pass_tomorrow else []

    # Scenarios where we expect a ValueNotFound
    if expect_raise:
        with pytest.raises(ValueNotFound):
            calculate_non_sequential_cheapest_hours(
                today=today_valid,
                tomorrow=tomorrow_data,
                number_of_slots=3,
                starting_today=starting_today,
                first_hour=first_hour,
                last_hour=last_hour,
            )

    # Scenarios with valid data
    else:
        result, expires_today_only = calculate_non_sequential_cheapest_hours(
            today=today_valid,
            tomorrow=tomorrow_data,
            number_of_slots=3,
            starting_today=starting_today,
            first_hour=first_hour,
            last_hour=last_hour,
        )

        assert expires_today_only is (not pass_tomorrow)
        assert isinstance(result, dict)
        assert "list" in result
        assert "extra" in result
        assert len(result["list"]) > 0


@freeze_time("2025-01-02 14:25+03:00")
def test_overnight_window_23_to_22_non_sequential_full_config(
    today_valid,
    tomorrow_valid,
) -> None:
    """Regression test: exact reported configuration must return a result.

    first_hour=23, last_hour=22, starting_today=True, non-sequential,
    number_of_slots=12. The window runs from today 23:00 to tomorrow 22:00
    and therefore requires tomorrow's prices.
    """
    result, expires_today_only = calculate_non_sequential_cheapest_hours(
        today=today_valid,
        tomorrow=tomorrow_valid,
        number_of_slots=12,
        starting_today=True,
        first_hour=23,
        last_hour=22,
    )

    assert expires_today_only is False
    assert len(result["list"]) > 0

    # All selected slots must fall inside the window today 23:00 .. tomorrow 22:00
    first_slot = result["list"][0]
    last_slot = result["list"][-1]
    first_local = dt_util.as_local(first_slot["start"])
    last_local = dt_util.as_local(last_slot["end"])
    assert first_local.date() == date(2025, 1, 2) and first_local.hour == 23
    assert last_local.date() == date(2025, 1, 3) and last_local.hour <= 22

    # 12 slots selected in total
    total_slots = sum(
        int((item["end"] - item["start"]).total_seconds() // 3600)
        for item in result["list"]
    )
    assert total_slots == 12


@pytest.mark.parametrize(
    "min_seq_slots, inversed, number_of_slots, expected_ranges",
    [
        # Scenario 1: Test default behavior
        (1, False, 3, [("10:00", "11:00"), ("12:00", "14:00")]),
        # Scenario 2: Test with non divisible min_seq_slots
        # DP-optimal: a single block of 3 at 01:00-04:00 (8.287) is cheaper
        # than the greedy 12:00-15:00 (8.335) the pre-DP solver returned.
        (2, False, 3, [("01:00", "04:00")]),
        # Scenario 3: Test with non divisible min_seq_slots 2
        (3, False, 5, [("01:00", "06:00")]),
        # Scenario 4: Slots expected during nighttime and during daytime
        (4, False, 10, [("00:00", "06:00"), ("12:00", "16:00")]),
    ],
)
def test_cheapest_hours_min_seq_slots_scenarios(
    today_valid2,
    tomorrow_valid,
    min_seq_slots,
    inversed,
    number_of_slots,
    expected_ranges: list[tuple[str, str]],
) -> None:
    """Test non-sequential cheapest/expensive hours respecting min_seq_slots."""

    result, _ = calculate_non_sequential_cheapest_hours(
        today=today_valid2,
        tomorrow=tomorrow_valid,
        number_of_slots=number_of_slots,
        starting_today=False,
        first_hour=0,
        last_hour=23,
        min_seq_slots=min_seq_slots,
        inversed=inversed,
    )

    # Format outcomes to readable time windows
    actual_ranges = [
        (
            seq_slots["start"].strftime("%H:%M"),
            seq_slots["end"].strftime("%H:%M"),
        )
        for seq_slots in result["list"]
    ]

    # Check if outcomes meet expectations
    assert actual_ranges == expected_ranges

    assert isinstance(result, dict)
    assert "list" in result
    assert "extra" in result
    assert len(result["list"]) > 0

    for seq_slots in result["list"]:
        duration_minutes = (seq_slots["end"] - seq_slots["start"]).total_seconds() / 60
        slots_count = int(duration_minutes / 60)
        assert slots_count >= min_seq_slots


def test_price_limit_reduces_slots_to_respect_min_seq() -> None:
    prices = [
        95.75,
        96.43,
        99.12,
        97.17,
        98.36,
        88.70,
        84.91,
        86.20,
        81.82,
        78.38,
        75.84,
        80.45,
        82.29,
        82.35,
        76.78,
        70.47,
        67.09,
        67.67,
        71.06,
        70.55,
        81.58,
        82.36,
        84.34,
        95.94,
        85.62,
        99.84,
        109.54,
        123.34,
        125.17,
        124.79,
    ]
    # The only runs of allowed slots (price <= 80) are 09-10 (length 2, below
    # min_seq_slots) and 14-19 (length 6): the latter is the only feasible
    # block, so the selection is reduced to those six slots.
    result = select_slots(
        prices,
        SelectionRules(number_of_slots=8, min_seq_slots=4, price_limit=80),
    )

    assert result == list(range(14, 20))  # 03:30-05:00


@pytest.mark.parametrize(
    "number_of_slots, number_of_blocks, inversed, expected_ranges",
    [
        # Example 1: 6 slots divided by 2 blocks
        (6, 2, False, [("01:00", "04:00"), ("12:00", "15:00")]),
        # Example 2: 7 slots divided by 2 blocks
        (7, 2, False, [("01:00", "05:00"), ("12:00", "15:00")]),
        # Example 3: 9 slots divided by 3 blocks
        (9, 3, False, [("01:00", "04:00"), ("08:00", "11:00"), ("12:00", "15:00")]),
        # Example 4: 10 slots divided by 3 blocks
        (10, 3, False, [("01:00", "05:00"), ("08:00", "11:00"), ("12:00", "15:00")]),
        # Example 4: Inversed, 4 slots divided by 2 blocks
        (4, 2, True, [("11:00", "13:00"), ("14:00", "16:00")]),
    ],
)
def test_cheapest_hours_number_of_blocks_scenarios(
    today_valid2,
    tomorrow_valid,
    number_of_slots: int,
    number_of_blocks: int,
    inversed: bool,
    expected_ranges: list[tuple[str, str]],
) -> None:
    """Test non-sequential cheapest/expensive hours respecting number_of_blocks."""

    result, _ = calculate_non_sequential_cheapest_hours(
        today=today_valid2,
        tomorrow=tomorrow_valid,
        number_of_slots=number_of_slots,
        starting_today=False,
        first_hour=0,
        last_hour=23,
        number_of_blocks=number_of_blocks,
        inversed=inversed,
    )

    # Format outcomes to readable time windows
    actual_ranges = [
        (
            seq_slots["start"].strftime("%H:%M"),
            seq_slots["end"].strftime("%H:%M"),
        )
        for seq_slots in result["list"]
    ]

    # 1. Check if the generated ranges match the exact expectations
    assert actual_ranges == expected_ranges

    # 2. Basic payload checks
    assert isinstance(result, dict)
    assert "list" in result
    assert "extra" in result
    assert len(result["list"]) > 0

    # 3. Calculate expected boundaries for block sizes
    effective_blocks = min(number_of_blocks, number_of_slots)
    expected_min_seq = number_of_slots // effective_blocks
    expected_max_seq = math.ceil(number_of_slots / effective_blocks)

    # 4. Check if the number of returned blocks matches expected number of blocks
    assert len(result["list"]) == effective_blocks

    # 5. Check if each block respects the calculated min and max bounds
    total_slots_selected = 0
    for seq_slots in result["list"]:
        duration_minutes = (seq_slots["end"] - seq_slots["start"]).total_seconds() / 60
        slots_count = int(duration_minutes / 60)

        assert expected_min_seq <= slots_count <= expected_max_seq
        total_slots_selected += slots_count

    # 6. Check if the total selected slots equal requested number_of_slots
    assert total_slots_selected == number_of_slots


@freeze_time("2024-07-22 14:25+03:00")
def test_non_sequential_flexible_slots_respect_flexible_limit(
    today_valid, tomorrow_valid
) -> None:
    """Flexible slots must individually satisfy the flexible limit.

    Base 3 cheapest are 10 (1.547), 13 (1.71) and 12 (1.851). Only two more
    blocks of 3 can be filled with slots within the flexible limit of 4.0
    (hours 0-2 and 4-6); the solver degrades to 6 slots in 2 blocks instead of
    violating the limit (the pre-refactor solver selected hour 14, 4.774).
    """
    result, _ = calculate_non_sequential_cheapest_hours(
        today=today_valid,
        tomorrow=tomorrow_valid,
        number_of_slots=3,
        starting_today=False,
        first_hour=0,
        last_hour=23,
        number_of_blocks=3,
        max_number_of_slots=9,
        flexible_price_limit=4.0,
    )

    actual_ranges = [
        (item["start"].strftime("%H:%M"), item["end"].strftime("%H:%M"))
        for item in result["list"]
    ]
    assert actual_ranges == [("00:00", "03:00"), ("04:00", "07:00")]
    assert result["extra"]["max_price"] <= 4.0


@freeze_time("2024-07-22 14:25+03:00")
def test_non_sequential_flexible_with_min_seq_slots_keeps_blocks(
    today_valid, tomorrow_valid
) -> None:
    """Flexible extension obeys min_seq_slots.

    Base 2 cheapest are 10 (1.547) and 13 (1.71). Hour 10 cannot form a block
    of 2 (its neighbours exceed the flexible limit of 3.0), so it is dropped
    and the flexible slots fill 01:00-04:00 and 12:00-14:00 instead.
    """
    result, _ = calculate_non_sequential_cheapest_hours(
        today=today_valid,
        tomorrow=tomorrow_valid,
        number_of_slots=2,
        starting_today=False,
        first_hour=0,
        last_hour=23,
        min_seq_slots=2,
        max_number_of_slots=6,
        flexible_price_limit=3.0,
    )

    actual_ranges = [
        (item["start"].strftime("%H:%M"), item["end"].strftime("%H:%M"))
        for item in result["list"]
    ]
    assert actual_ranges == [("01:00", "04:00"), ("12:00", "14:00")]

    for item in result["list"]:
        slots_count = int((item["end"] - item["start"]).total_seconds() / 60 / 60)
        assert slots_count >= 2
