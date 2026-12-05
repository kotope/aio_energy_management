"""Tests for the pure slot-selection solver in selection.py."""

from custom_components.aio_energy_management.cheapest_hours.selection import (
    SelectionRules,
    select_slots,
)


def test_multi_block_selects_cheapest_slots() -> None:
    """Plain selection picks the cheapest slots, chronologically ordered."""
    prices = [5.0, 1.0, 4.0, 2.0, 6.0, 3.0]
    rules = SelectionRules(number_of_slots=3)
    assert select_slots(prices, rules) == [1, 3, 5]


def test_multi_block_ties_resolve_to_earliest() -> None:
    """Equal prices resolve to the earliest slots."""
    prices = [2.0, 2.0, 2.0, 2.0, 2.0]
    rules = SelectionRules(number_of_slots=2)
    assert select_slots(prices, rules) == [0, 1]


def test_multi_block_respects_min_seq_slots_with_gaps() -> None:
    """Blocks have bounded length and are separated by a mandatory gap."""
    prices = [1.0, 1.0, 1.0, 9.0, 1.0, 1.0, 9.0, 9.0, 9.0, 9.0]
    rules = SelectionRules(number_of_slots=4, min_seq_slots=2)
    # Two blocks of two: 0-1 and 4-5. A single block of four is not contiguous
    # on allowed slots and blocks never merge across the gap.
    assert select_slots(prices, rules) == [0, 1, 4, 5]


def test_multi_block_number_of_blocks_caps_block_count() -> None:
    """number_of_blocks caps the number of separate contiguous blocks."""
    prices = [1.0, 9.0, 1.0, 9.0, 1.0]
    # Without a cap, three singleton blocks (0, 2, 4) are cheapest.
    assert select_slots(prices, SelectionRules(number_of_slots=3)) == [0, 2, 4]
    # A cap of two blocks forces grouping: 0-1 plus the singleton 4.
    assert select_slots(
        prices, SelectionRules(number_of_slots=3, number_of_blocks=2)
    ) == [0, 1, 4]
    # A cap of one block yields a single contiguous block.
    assert select_slots(
        prices, SelectionRules(number_of_slots=3, number_of_blocks=1)
    ) == [0, 1, 2]


def test_multi_block_inversed_selects_most_expensive() -> None:
    """Inversed selection picks the most expensive slots."""
    prices = [5.0, 1.0, 4.0, 2.0, 6.0, 3.0]
    rules = SelectionRules(number_of_slots=2, inversed=True)
    assert select_slots(prices, rules) == [0, 4]


def test_multi_block_fallback_when_block_rules_infeasible() -> None:
    """When blocks cannot satisfy min_seq_slots, cheapest slots are returned."""
    prices = [5.0, 1.0, 4.0, 2.0, 6.0, 3.0]
    # Only one contiguous run of allowed slots shorter than min_block.
    rules = SelectionRules(
        number_of_slots=3,
        min_seq_slots=2,
        price_limit=2.5,
    )
    # Allowed slots: 1 (1.0) and 3 (2.0), never two consecutive: fallback.
    assert select_slots(prices, rules) == [1, 3]


def test_single_block_anchors_on_cheapest_block() -> None:
    """The sequential anchor is the cheapest contiguous block of quota slots."""
    prices = [5.0, 1.0, 2.0, 9.0, 1.0, 2.0, 5.0]
    rules = SelectionRules(number_of_slots=3, single_block=True)
    # Block 0-2 sums to 8.0, block 3-5 sums to 12.0.
    assert select_slots(prices, rules) == [0, 1, 2]


def test_single_block_ties_resolve_to_earliest() -> None:
    """Equal block sums resolve to the earliest block."""
    prices = [2.0, 2.0, 2.0, 2.0, 2.0, 2.0]
    rules = SelectionRules(number_of_slots=2, single_block=True)
    assert select_slots(prices, rules) == [0, 1]


def test_single_block_price_limit_per_slot() -> None:
    """price_limit is a hard per-slot bound, also on a single block."""
    prices = [1.0, 2.0, 9.0, 1.0, 2.0, 5.0]
    # Slot 2 (9.0) violates the limit, so every block containing it is out:
    # the cheapest fully-allowed block is 0-1 (tie with 3-4, earliest wins).
    rules = SelectionRules(number_of_slots=2, single_block=True, price_limit=3.0)
    assert select_slots(prices, rules) == [0, 1]
    # No contiguous block of two survives a limit of 1.5: no slots at all.
    # TO DO: Validate the requirement of a continuous block
    rules = SelectionRules(number_of_slots=2, single_block=True, price_limit=1.5)
    assert select_slots(prices, rules) == []


def test_single_block_edge_growth_respects_price_limit() -> None:
    """Edge growth stops at slots that violate the regular price_limit."""
    prices = [2.8, 1.0, 2.0, 2.0, 1.0, 2.0, 5.0]
    # Anchor 1-3 (sum 5.0, earliest of the 5.0 ties). Left edge 0 (2.8) is
    # within the flexible limit but violates price_limit: dead side. Right
    # edges 4 (1.0) and 5 (2.0) fit; 6 (5.0) exceeds the flexible limit.
    rules = SelectionRules(
        number_of_slots=3,
        single_block=True,
        max_number_of_slots=6,
        flexible_limit=3.0,
        price_limit=2.5,
    )
    assert select_slots(prices, rules) == [1, 2, 3, 4, 5]


def test_single_block_growth_stops_at_flexible_limit() -> None:
    """Edge slots beyond the flexible limit are never added."""
    prices = [5.0, 1.0, 2.0, 9.0, 1.0, 2.0, 5.0]
    # Anchor 0-2 (sum 8.0, earliest of the 8.0 ties); right edge 3 (9.0) is
    # beyond the limit, so the block never grows.
    rules = SelectionRules(
        number_of_slots=3,
        single_block=True,
        max_number_of_slots=5,
        flexible_limit=2.0,
    )
    assert select_slots(prices, rules) == [0, 1, 2]


def test_single_block_grows_right_within_flexible_limit() -> None:
    """The block grows right while the edge slots stay within the limit."""
    prices = [5.0, 1.0, 2.0, 2.0, 1.0, 2.0, 9.0]
    # Anchor 1-3 (sum 5.0, earliest of the 5.0 ties); right edges 4 (1.0) and
    # 5 (2.0) fit within the limit and the cap of two extra slots is hit.
    rules = SelectionRules(
        number_of_slots=3,
        single_block=True,
        max_number_of_slots=5,
        flexible_limit=2.5,
    )
    assert select_slots(prices, rules) == [1, 2, 3, 4, 5]


def test_single_block_grows_left_within_flexible_limit() -> None:
    """The block grows left while the edge slots stay within the limit."""
    prices = [9.0, 1.5, 1.0, 1.0, 1.2, 0.8, 9.0, 9.0, 9.0]
    # Anchor 3-5 (sum 3.0); left edges 2 (1.0) and 1 (1.5) fit, after which
    # 0 (9.0) stops the growth; the right edge 6 (9.0) never fits.
    rules = SelectionRules(
        number_of_slots=3,
        single_block=True,
        max_number_of_slots=6,
        flexible_limit=2.5,
    )
    assert select_slots(prices, rules) == [1, 2, 3, 4, 5]


def test_single_block_edge_tie_prefers_earlier_slot() -> None:
    """On equal edge prices the left neighbour is grown first."""
    prices = [3.0, 1.0, 2.0, 3.0, 4.0, 5.0]
    rules = SelectionRules(
        number_of_slots=2,
        single_block=True,
        max_number_of_slots=3,
        flexible_limit=3.0,
    )
    # Anchor 1-2 (sum 3.0); both edge neighbours cost 3.0 and are within the
    # limit: the left one is grown first, capping the block at 3 slots.
    assert select_slots(prices, rules) == [0, 1, 2]


def test_flexible_slots_hard_limit_multi_block() -> None:
    """Extra slots beyond the base quota must satisfy the flexible limit."""
    prices = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
    # Base quota 2: slots 0, 1. Extra slots must be within 2.5: none (3.0+),
    # so the selection stays at the base.
    rules = SelectionRules(
        number_of_slots=2,
        max_number_of_slots=4,
        flexible_limit=2.5,
    )
    assert select_slots(prices, rules) == [0, 1]


def test_flexible_base_quota_exempt_from_flexible_limit() -> None:
    """The quota best-priced slots of the window are exempt from the limit."""
    prices = [9.0, 9.0, 1.0, 2.0, 3.0, 4.0]
    rules = SelectionRules(
        number_of_slots=2,
        max_number_of_slots=4,
        flexible_limit=1.5,
    )
    # Base: 2 (1.0) and 3 (2.0), exempt. Extras within 1.5: none. Result 2, 3.
    assert select_slots(prices, rules) == [2, 3]
