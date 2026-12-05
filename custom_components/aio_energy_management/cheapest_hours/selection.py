"""Pure slot-selection solver for the cheapest hours sensors.

One selection problem, one solver. ``math.py`` translates a sensor
configuration into ``SelectionRules`` and calls ``select_slots``; this module
owns every rule that decides which slots are selected:

* ``price_limit``            hard per-slot limit; no selected slot may exceed
                             it, flexible or not, on any selection shape
* ``max_number_of_slots`` + ``flexible_limit``
                             extra slots (on top of ``number_of_slots``) are
                             only allowed while within the flexible limit,
                             enforced as a hard bound when active
* ``min_seq_slots`` / ``number_of_blocks``
                             every block of consecutive slots has a bounded
                             length, and ``number_of_blocks`` caps the number
                             of separate blocks
* ``single_block``           the selection is one contiguous block grown at
                             its edges (sequential sensor)

One dynamic program sits behind ``select_slots``: it picks the largest
feasible number of slots and, for that number, the cheapest combination. The
sequential anchor is the same program asked for a single block of exactly
``number_of_slots``; the documented sequential rule of growing the block at
its edges under the flexible limit is applied to that anchor.
"""

from __future__ import annotations

from dataclasses import dataclass
import math

_INF = float("inf")


@dataclass(frozen=True)
class SelectionRules:
    """Declarative constraints for slot selection. Defaults are neutral."""

    number_of_slots: int
    inversed: bool = False
    price_limit: float | None = None
    # Flexible slots: active only when both values are set.
    max_number_of_slots: int | None = None
    flexible_limit: float | None = None
    # Block structure
    min_seq_slots: int = 1
    number_of_blocks: int | None = None  # takes precedence over min_seq_slots
    single_block: bool = False

    @property
    def flex_active(self) -> bool:
        """Return True when flexible slots are enabled."""
        return self.flexible_limit is not None and self.max_number_of_slots is not None

    @property
    def max_extra_slots(self) -> int:
        """Return how many slots beyond the base quota may be added."""
        if not self.flex_active:
            return 0
        return max(0, self.max_number_of_slots - self.number_of_slots)


def select_slots(
    prices: list[float],
    rules: SelectionRules,
    starting: int = 0,
    ending: int | None = None,
) -> list[int]:
    """Select slots from ``prices`` under ``rules``.

    ``prices`` must be chronological and contiguous (index adjacency equals
    time adjacency) and the window is ``prices[starting:ending]``. Returns
    absolute price indexes in chronological order.
    """
    ending = len(prices) if ending is None else ending
    # Determines the pane in which the search is performed.
    window = prices[starting:ending]
    n = len(window)
    # Support inversed searches
    mult = -1 if rules.inversed else 1
    # Total number of allowed slots
    quota = rules.number_of_slots
    if n == 0 or quota <= 0:
        return []

    if rules.single_block:
        # Documented sequential block rules: the cheapest contiguous block of
        # exactly ``number_of_slots`` anchors the selection and only the edge
        # slots grown afterwards must satisfy the flexible limit. The regular
        # ``price_limit`` binds every selected slot, flexible or not.

        # Marks each slot as allowed if it satisfies `price_limit` (accounting for
        # `inversed`).
        allowed = _within(window, rules.price_limit, rules.inversed)
        # Requests one contiguous block of exact length `quota` (`exact=True`
        # returns None if no valid block of that length exists).
        anchor = _dp(
            window,
            mult,
            allowed=allowed,
            k_max=quota,
            min_block=quota,
            max_block=quota,
            exact=True,
        )
        # Returns empty list if no valid block could be found.
        if anchor is None:
            return []
        # If flexible is active, try to expand the block into adjacent slots.
        if rules.flex_active:
            anchor = _grow_edges(
                window,
                anchor,
                rules.max_extra_slots,
                rules.flexible_limit,
                mult,
                allowed,
            )
        return [starting + i for i in anchor]

    # Non sequential blocks: ``price_limit`` binds every selected slot; the flexible
    # limit is a hard bound on every slot beyond the ``number_of_slots``
    # best-priced slots of the window (the base, which stays exempt).

    # Checks if each slot is eligible to the price_limit.
    eligible = _within(window, rules.price_limit, rules.inversed)
    # Checks if each slot is eligible to the flexible_limit
    flex_ok = _within(window, rules.flexible_limit, rules.inversed)
    # Marks the `quota` best-priced slots in the window as exempt from
    # `flexible_limit` (while `price_limit` still applies).
    exempt = [False] * n
    for idx in sorted(range(n), key=lambda i: (window[i] * mult, i))[:quota]:
        exempt[idx] = True
    # Marks slots as allowed only if they pass `price_limit` and either fit
    # within `flexible_limit` or are marked `exempt`.
    allowed = [
        ok and (flex or free) for ok, flex, free in zip(eligible, flex_ok, exempt)
    ]

    # Determines min_block and max_block for non-sequential blocks.
    min_block = 1
    max_block = n
    # Starts with number_of_blocks since it takes precedence over min_seq_slots
    if rules.number_of_blocks and rules.number_of_blocks > 0:
        total = quota + rules.max_extra_slots
        blocks = min(rules.number_of_blocks, total)
        min_block = max(1, total // blocks)
        max_block = max(min_block, math.ceil(total / blocks))
    elif rules.min_seq_slots > 1:
        min_block = rules.min_seq_slots

    return [
        starting + i
        for i in _dp(
            window,
            mult,
            allowed=allowed,
            k_max=min(quota + rules.max_extra_slots, n),
            min_block=min_block,
            max_block=max_block,
            exact=False,
            quota=quota,
            max_blocks=(
                rules.number_of_blocks
                if rules.number_of_blocks and rules.number_of_blocks > 0
                else None
            ),
        )
    ]


def _dp(
    window: list[float],
    mult: int,
    *,
    allowed: list[bool],
    k_max: int,
    min_block: int,
    max_block: int,
    exact: bool,
    quota: int = 0,
    max_blocks: int | None = None,
) -> list[int] | None:
    """Cheapest selection of blocks under the given bounds, backward DP.

    ``dp[i][k]`` holds the cheapest way to select ``k`` more slots from slots
    ``i..n-1`` given slot ``i-1`` is not selected. Values are ``(cost,
    indexes)`` pairs compared lexicographically, so equal-cost selections
    resolve to the earliest slots. Every block is followed by a mandatory gap
    so blocks never merge, which keeps the block-length bounds valid.

    When ``max_blocks`` is set, the state carries the remaining block budget:
    ``dp[i][k][b]`` is the cheapest selection of ``k`` more slots using at
    most ``b`` more blocks; starting a block consumes one unit of budget.
    Without it the budget dimension collapses to a single entry that is never
    consumed, which is exactly the unbounded selection.

    With ``exact`` only all ``k_max`` slots count and ``None`` is returned
    when infeasible. Otherwise the largest feasible count wins, falling back
    to the ``quota`` cheapest allowed slots when nothing is feasible.
    """

    # Precompute contiguous allowed-slot lengths and prefix sums so the DP can
    # evaluate candidate blocks from index i in O(1).
    n = len(window)
    run_allowed = [0] * (n + 1)
    for i in range(n - 1, -1, -1):
        run_allowed[i] = run_allowed[i + 1] + 1 if allowed[i] else 0

    prefix = [0.0]
    for price in window:
        prefix.append(prefix[-1] + price * mult)

    # Set capped to True if max_blocks is defined and set the budget.
    capped = max_blocks is not None
    budget = min(max_blocks, k_max) if capped else 0
    # Create a 3D table for the DP
    dp: list[list[list[tuple[float, tuple[int, ...]]]]] = [
        [[(_INF, ())] * (budget + 1) for _ in range(k_max + 1)] for _ in range(n + 1)
    ]
    dp[n][0] = [(0.0, ())] * (budget + 1)

    # The DP engine
    for i in range(n - 1, -1, -1):
        for k in range(k_max + 1):
            for b in range(budget + 1):
                best = dp[i + 1][k][b]  # skip slot i

                # Start a block of ``length`` slots at i (over allowed slots
                # only), followed by a mandatory gap so blocks never merge.
                # Only a capped selection spends budget on a new block.
                if not capped or b > 0:
                    rest_b = b - 1 if capped else b
                    for length in range(
                        min_block, min(max_block, k, run_allowed[i]) + 1
                    ):
                        rest_cost, rest_indexes = dp[min(i + length + 1, n)][
                            k - length
                        ][rest_b]
                        if rest_cost == _INF:
                            continue
                        candidate = (
                            prefix[i + length] - prefix[i] + rest_cost,
                            tuple(range(i, i + length)) + rest_indexes,
                        )
                        best = min(best, candidate)

                dp[i][k][b] = best

    # Require all `k_max` slots (equal to `quota` for a sequential anchor);
    # return None if no valid selection of that exact size is possible.
    if exact:
        if dp[0][k_max][budget][0] == _INF:
            return None
        return list(dp[0][k_max][budget][1])

    # Selects the largest feasible slot count (up to k_max) for which the DP
    # found a valid solution under the active rules.
    best_k = max(
        (
            k
            for k in range(k_max + 1)
            if any(dp[0][k][b][0] < _INF for b in range(budget + 1))
        ),
        default=0,
    )
    if best_k == 0:
        # The block rules cannot be satisfied (e.g. number_of_slots below
        # min_block): fall back to the cheapest allowed slots.
        candidates = sorted(
            (i for i in range(n) if allowed[i]), key=lambda i: window[i] * mult
        )
        return sorted(candidates[:quota])
    best_b = min(b for b in range(budget + 1) if dp[0][best_k][b][0] < _INF)
    return list(dp[0][best_k][best_b][1])


def _grow_edges(
    window: list[float],
    anchor: list[int],
    max_extra: int,
    limit: float,
    mult: int,
    allowed: list[bool],
) -> list[int]:
    """Grow the contiguous ``anchor`` block at its edges while within ``limit``.

    The block never grows outside the window, over a slot that violates the
    regular ``price_limit`` (``allowed``), or past a neighbour beyond the
    flexible ``limit``. On equal prices the earlier (left) slot is preferred.
    """
    start, end = anchor[0], anchor[-1] + 1
    for _ in range(max_extra):
        candidates = []
        if start > 0 and allowed[start - 1]:
            candidates.append((window[start - 1] * mult, 0))
        if end < len(window) and allowed[end]:
            candidates.append((window[end] * mult, 1))
        if not candidates:
            break
        score, side = min(candidates)
        if score > limit * mult:
            # The best remaining neighbour exceeds the limit, so the other
            # one does too.
            break
        if side == 0:
            start -= 1
        else:
            end += 1
    return list(range(start, end))


def _within(window: list[float], limit: float | None, inversed: bool) -> list[bool]:
    """Per-slot predicate for a price limit (all slots pass when None)."""
    if limit is None:
        return [True] * len(window)
    if inversed:
        return [price >= limit for price in window]
    return [price <= limit for price in window]
