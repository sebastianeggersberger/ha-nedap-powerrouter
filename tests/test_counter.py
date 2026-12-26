"""Tests for the continuous energy counters."""

from custom_components.nedap_powerrouter.counter import EnergyCounter

MINUTE = 60
HOUR = 60 * MINUTE


def feed(counter: EnergyCounter, *readings: tuple[float, float]) -> list:
    """Feed (time, reading) pairs, return the value after each of them."""
    values = []
    for now, raw in readings:
        counter.update(raw, now)
        values.append(counter.value)
    return values


def test_unchanged_as_long_as_the_device_counts_up() -> None:
    """The value is the raw reading, also after a long break."""
    assert feed(
        EnergyCounter("test"),
        (0, 5_000_000),
        (MINUTE, 5_000_040),
        (2 * MINUTE, 5_000_040),
        (10 * HOUR, 5_012_000),
    ) == [5_000_000, 5_000_040, 5_000_040, 5_012_000]


def test_zeros_are_ignored() -> None:
    """Zeros never count, no matter how many there are."""
    counter = EnergyCounter("test")
    assert feed(counter, (0, 0)) == [None]
    assert feed(counter, (MINUTE, 8_000_000)) == [8_000_000]
    assert set(
        feed(counter, *((n * MINUTE, 0) for n in range(2, 500)))
    ) == {8_000_000}
    assert feed(counter, (500 * MINUTE, 8_000_100)) == [8_000_100]


def test_single_outliers_are_ignored() -> None:
    """A single wrong reading changes nothing, in either direction."""
    assert feed(
        EnergyCounter("test"),
        (0, 5_000_000),
        (1 * MINUTE, 4_000_000),
        (2 * MINUTE, 5_000_050),
        (3 * MINUTE, 9_000_000),
        (4 * MINUTE, 5_000_100),
    ) == [5_000_000, 5_000_000, 5_000_050, 5_000_050, 5_000_100]


def test_continues_after_going_back_to_an_older_reading() -> None:
    """Energy is neither lost nor counted twice if the device goes back."""
    assert feed(
        EnergyCounter("test"),
        (0, 5_020_000),
        # The device wakes up with the counter stored 20 kWh earlier
        (8 * HOUR, 5_000_000),
        (8 * HOUR + 1 * MINUTE, 5_000_010),
        (8 * HOUR + 2 * MINUTE, 5_000_020),
        (8 * HOUR + 3 * MINUTE, 5_000_030),
    ) == [5_020_000, 5_020_000, 5_020_000, 5_020_020, 5_020_030]


def test_returns_to_the_raw_reading() -> None:
    """There is no lasting offset if the device finds its counter again."""
    readings = [(n * MINUTE, 5_000_000) for n in range(1, 4)]
    readings += [(n * MINUTE, 5_020_000) for n in range(4, 7)]
    counter = EnergyCounter("test")
    values = feed(counter, (0, 5_020_000), *readings)
    assert set(values) == {5_020_000}


def test_restore() -> None:
    """The counter continues after a restart."""
    counter = EnergyCounter("test")
    feed(counter, (0, 5_020_000), *((n * MINUTE, 5_000_000) for n in range(1, 4)))
    restored = EnergyCounter("test")
    restored.restore(counter.as_dict())
    assert feed(restored, (HOUR, 5_000_500)) == [5_020_500]
