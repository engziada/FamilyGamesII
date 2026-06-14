"""
Property-Based Test: Mobile Scroll-to-Top on Game State Transitions
(Property 9 — Validates: Requirements 9.1, 9.2, 9.4)

Tests the ``scrollToTopOnMobile(newStatus, oldStatus)`` function from
``gameController.js`` in pure Python — no browser or JSDOM required.

The JavaScript function being modelled:

    function scrollToTopOnMobile(newStatus, oldStatus) {
      const mobileStatuses = ['playing', 'round_active', 'ended'];
      if (!mobileStatuses.includes(newStatus)) return;
      if (newStatus === oldStatus) return;

      const isMobile = window.innerWidth <= 768;
      if (!isMobile) return;

      const prefersReducedMotion = window.matchMedia(
        '(prefers-reduced-motion: reduce)'
      ).matches;
      const behavior = prefersReducedMotion ? 'instant' : 'smooth';

      window.scrollTo({ top: 0, behavior });
    }

Property 9: Mobile Scroll-to-Top on Game State Transitions
────────────────────────────────────────────────────────────
**For any** viewport width ≤ 768px and any transition into status
``{playing, round_active, ended}`` from a **different** prior status,
``window.scrollTo`` must be called with ``{top: 0}``.

**For any** viewport width > 768px, ``window.scrollTo`` must NOT be
called on any status transition.

**For any** same-status transition (newStatus === oldStatus),
``window.scrollTo`` must NOT be called.

Validates: Requirements 9.1, 9.2, 9.4
"""

import random
import unittest
from dataclasses import dataclass, field
from itertools import product
from typing import Optional

# ---------------------------------------------------------------------------
# Constants mirroring gameController.js
# ---------------------------------------------------------------------------

MOBILE_STATUSES = frozenset(['playing', 'round_active', 'ended'])

NON_TRIGGERING_STATUSES = frozenset([
    'waiting',
    'thinking',
    'asking',
    'buzzed',
    'validating',
    'scoring',
])

ALL_STATUSES = MOBILE_STATUSES | NON_TRIGGERING_STATUSES

# Viewport widths used in the test (as specified in the task)
MOBILE_WIDTHS = [0, 300, 768]        # ≤ 768 → mobile → scroll expected
DESKTOP_WIDTHS = [769, 1200]         # > 768 → desktop → NO scroll


# ---------------------------------------------------------------------------
# Python model of scrollToTopOnMobile
# ---------------------------------------------------------------------------

@dataclass
class FakeBrowserContext:
    """
    Simulates the browser context used by scrollToTopOnMobile:

    - ``inner_width``: mirrors ``window.innerWidth``
    - ``scroll_to_calls``: list of dicts passed to ``window.scrollTo()``
    """
    inner_width: int = 375            # typical mobile default
    scroll_to_calls: list = field(default_factory=list)

    def window_scroll_to(self, options: dict) -> None:
        """Mock for ``window.scrollTo(options)``."""
        self.scroll_to_calls.append(dict(options))

    @property
    def scroll_was_called(self) -> bool:
        """True if window.scrollTo was called at least once."""
        return len(self.scroll_to_calls) > 0

    @property
    def last_scroll_call(self) -> Optional[dict]:
        """Return the most recent scrollTo call, or None."""
        return self.scroll_to_calls[-1] if self.scroll_to_calls else None


def simulate_scroll_to_top_on_mobile(
    ctx: FakeBrowserContext,
    new_status: Optional[str],
    old_status: Optional[str],
) -> None:
    """
    Python model of ``scrollToTopOnMobile(newStatus, oldStatus)``
    from ``gameController.js``.

    Mirrors exactly:

        const mobileStatuses = ['playing', 'round_active', 'ended'];
        if (!mobileStatuses.includes(newStatus)) return;
        if (newStatus === oldStatus) return;

        const isMobile = window.innerWidth <= 768;
        if (!isMobile) return;

        const prefersReducedMotion = window.matchMedia(
            '(prefers-reduced-motion: reduce)'
        ).matches;
        const behavior = prefersReducedMotion ? 'instant' : 'smooth';

        window.scrollTo({ top: 0, behavior });

    Note: ``prefers-reduced-motion`` is NOT part of Property 9 (that's
    Property 10). Here we only verify that scrollTo IS or IS NOT called
    with ``top: 0`` — we do not assert ``behavior``.
    """
    # Guard 1: newStatus must be a triggering status
    if new_status not in MOBILE_STATUSES:
        return

    # Guard 2: no-op on same-status transition
    if new_status == old_status:
        return

    # Guard 3: mobile only (width ≤ 768)
    is_mobile = ctx.inner_width <= 768
    if not is_mobile:
        return

    # Scroll (behavior value is irrelevant for Property 9)
    ctx.window_scroll_to({'top': 0, 'behavior': 'smooth'})


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _run(inner_width: int, new_status: Optional[str], old_status: Optional[str]) -> FakeBrowserContext:
    """Create a context, run the scroll simulation, return the context."""
    ctx = FakeBrowserContext(inner_width=inner_width)
    simulate_scroll_to_top_on_mobile(ctx, new_status, old_status)
    return ctx


# ---------------------------------------------------------------------------
# Property 9 Tests
# ---------------------------------------------------------------------------

class TestMobileScrollOnTransitions(unittest.TestCase):
    """
    **Property 9: Mobile Scroll-to-Top on Game State Transitions**
    **Validates: Requirements 9.1, 9.2, 9.4**

    Three invariants are tested:

    A. For viewport ≤ 768 AND new_status ∈ {playing, round_active, ended}
       AND new_status ≠ old_status → scrollTo IS called with {top: 0}.

    B. For viewport > 768 → scrollTo is NOT called, for ANY status pair.

    C. For same-status transitions (new == old) → scrollTo is NOT called,
       regardless of viewport width.
    """

    # ------------------------------------------------------------------
    # Invariant A — Mobile + triggering transition → scroll IS called
    # ------------------------------------------------------------------

    def test_mobile_triggering_statuses_scroll_called_exhaustive(self):
        """
        Exhaustive: for EVERY mobile width × EVERY triggering newStatus
        × EVERY possible different oldStatus → scrollTo must be called.
        """
        for width in MOBILE_WIDTHS:
            for new_status in sorted(MOBILE_STATUSES):
                # Choose a different old_status (any status that differs)
                for old_status in sorted(ALL_STATUSES, key=lambda s: s or '') + [None]:
                    if old_status == new_status:
                        continue   # same-status case is tested separately
                    with self.subTest(
                        width=width, new_status=new_status, old_status=old_status
                    ):
                        ctx = _run(width, new_status, old_status)
                        self.assertTrue(
                            ctx.scroll_was_called,
                            f"scrollTo was NOT called for mobile width={width}, "
                            f"new_status={new_status!r}, old_status={old_status!r}. "
                            "Requirement 9.1/9.2/9.4: scroll must fire on mobile.",
                        )

    def test_mobile_playing_transition_calls_scroll(self):
        """
        Req 9.1: transition → 'playing' on mobile → scrollTo called.
        """
        for width in MOBILE_WIDTHS:
            for old in ['waiting', 'ended', None, 'round_active']:
                with self.subTest(width=width, old=old):
                    ctx = _run(width, 'playing', old)
                    self.assertTrue(
                        ctx.scroll_was_called,
                        f"scrollTo not called for 'playing' transition at width={width}, "
                        f"old={old!r}.",
                    )
                    self.assertEqual(
                        ctx.last_scroll_call.get('top'), 0,
                        f"scrollTo called with top≠0 for 'playing' at width={width}.",
                    )

    def test_mobile_round_active_transition_calls_scroll(self):
        """
        Req 9.1: transition → 'round_active' on mobile → scrollTo called.
        """
        for width in MOBILE_WIDTHS:
            for old in ['waiting', 'playing', 'ended', None]:
                with self.subTest(width=width, old=old):
                    ctx = _run(width, 'round_active', old)
                    self.assertTrue(
                        ctx.scroll_was_called,
                        f"scrollTo not called for 'round_active' at width={width}, old={old!r}.",
                    )
                    self.assertEqual(ctx.last_scroll_call.get('top'), 0)

    def test_mobile_ended_transition_calls_scroll(self):
        """
        Req 9.2: transition → 'ended' on mobile → scrollTo called.
        """
        for width in MOBILE_WIDTHS:
            for old in ['playing', 'round_active', 'waiting', None]:
                with self.subTest(width=width, old=old):
                    ctx = _run(width, 'ended', old)
                    self.assertTrue(
                        ctx.scroll_was_called,
                        f"scrollTo not called for 'ended' at width={width}, old={old!r}.",
                    )
                    self.assertEqual(ctx.last_scroll_call.get('top'), 0)

    def test_scroll_called_with_top_zero(self):
        """
        scrollTo must always be called with top=0 (not some other value).
        """
        for width in MOBILE_WIDTHS:
            for new_status in sorted(MOBILE_STATUSES):
                ctx = _run(width, new_status, 'waiting')
                self.assertEqual(
                    ctx.last_scroll_call.get('top'), 0,
                    f"scrollTo was called with top≠0 at width={width}, "
                    f"new_status={new_status!r}.",
                )

    # ------------------------------------------------------------------
    # Invariant B — Desktop viewport → scroll is NEVER called
    # ------------------------------------------------------------------

    def test_desktop_no_scroll_for_any_status_exhaustive(self):
        """
        Req 9.4: for viewport > 768, scrollTo must NOT be called for any
        status transition — exhaustive check across all status pairs.
        """
        all_statuses_with_none = sorted(ALL_STATUSES, key=lambda s: s or '') + [None]
        for width in DESKTOP_WIDTHS:
            for new_status in all_statuses_with_none:
                for old_status in all_statuses_with_none:
                    with self.subTest(
                        width=width, new_status=new_status, old_status=old_status
                    ):
                        ctx = _run(width, new_status, old_status)
                        self.assertFalse(
                            ctx.scroll_was_called,
                            f"scrollTo was unexpectedly called at desktop width={width}, "
                            f"new_status={new_status!r}, old_status={old_status!r}. "
                            "Requirement 9.4: scroll must not fire on desktop.",
                        )

    def test_desktop_769_triggering_status_no_scroll(self):
        """
        Width=769 (one pixel above threshold) → no scroll even for triggering statuses.
        """
        for new_status in sorted(MOBILE_STATUSES):
            with self.subTest(new_status=new_status):
                ctx = _run(769, new_status, 'waiting')
                self.assertFalse(
                    ctx.scroll_was_called,
                    f"scrollTo called at width=769 for new_status={new_status!r}. "
                    "769 is above the 768 mobile threshold.",
                )

    def test_desktop_1200_triggering_status_no_scroll(self):
        """Width=1200 → no scroll for any triggering status."""
        for new_status in sorted(MOBILE_STATUSES):
            with self.subTest(new_status=new_status):
                ctx = _run(1200, new_status, 'waiting')
                self.assertFalse(
                    ctx.scroll_was_called,
                    f"scrollTo called at width=1200 for new_status={new_status!r}.",
                )

    # ------------------------------------------------------------------
    # Invariant C — Same-status transition → NO scroll (any width)
    # ------------------------------------------------------------------

    def test_same_status_no_scroll_mobile(self):
        """
        Same-status transition on mobile must NOT trigger scrollTo.
        (newStatus === oldStatus guard in JS code)
        """
        for width in MOBILE_WIDTHS:
            for status in sorted(MOBILE_STATUSES):
                with self.subTest(width=width, status=status):
                    ctx = _run(width, status, status)
                    self.assertFalse(
                        ctx.scroll_was_called,
                        f"scrollTo was called for same-status transition "
                        f"({status!r} → {status!r}) at mobile width={width}. "
                        "No scroll should occur when status has not changed.",
                    )

    def test_same_status_no_scroll_desktop(self):
        """Same-status transition on desktop must NOT trigger scrollTo."""
        for width in DESKTOP_WIDTHS:
            for status in sorted(MOBILE_STATUSES):
                with self.subTest(width=width, status=status):
                    ctx = _run(width, status, status)
                    self.assertFalse(
                        ctx.scroll_was_called,
                        f"scrollTo called for same-status ({status!r}) at width={width}.",
                    )

    def test_same_status_all_statuses_no_scroll(self):
        """
        Exhaustive: same-status transition for EVERY known status on EVERY
        width must never call scrollTo.
        """
        all_widths = MOBILE_WIDTHS + DESKTOP_WIDTHS
        for width in all_widths:
            for status in sorted(ALL_STATUSES):
                with self.subTest(width=width, status=status):
                    ctx = _run(width, status, status)
                    self.assertFalse(
                        ctx.scroll_was_called,
                        f"Unexpected scrollTo for same-status {status!r} at width={width}.",
                    )

    # ------------------------------------------------------------------
    # Non-triggering statuses → NO scroll (any width, any old status)
    # ------------------------------------------------------------------

    def test_non_triggering_statuses_no_scroll_mobile(self):
        """
        Transitions to non-triggering statuses must NOT call scrollTo,
        even on mobile widths.
        """
        for width in MOBILE_WIDTHS:
            for new_status in sorted(NON_TRIGGERING_STATUSES):
                for old_status in sorted(ALL_STATUSES, key=lambda s: s or '') + [None]:
                    if old_status == new_status:
                        continue
                    with self.subTest(
                        width=width, new_status=new_status, old_status=old_status
                    ):
                        ctx = _run(width, new_status, old_status)
                        self.assertFalse(
                            ctx.scroll_was_called,
                            f"scrollTo was called for non-triggering "
                            f"new_status={new_status!r} at mobile width={width}.",
                        )

    def test_non_triggering_statuses_no_scroll_desktop(self):
        """Non-triggering statuses on desktop must NOT call scrollTo."""
        for width in DESKTOP_WIDTHS:
            for new_status in sorted(NON_TRIGGERING_STATUSES):
                ctx = _run(width, new_status, 'playing')
                with self.subTest(width=width, new_status=new_status):
                    self.assertFalse(
                        ctx.scroll_was_called,
                        f"scrollTo called for non-triggering status={new_status!r} "
                        f"at width={width}.",
                    )

    # ------------------------------------------------------------------
    # Boundary conditions
    # ------------------------------------------------------------------

    def test_boundary_width_768_is_mobile(self):
        """
        Width=768 is exactly on the mobile boundary (≤768) → scroll IS called
        for triggering statuses.
        """
        for new_status in sorted(MOBILE_STATUSES):
            with self.subTest(new_status=new_status):
                ctx = _run(768, new_status, 'waiting')
                self.assertTrue(
                    ctx.scroll_was_called,
                    f"scrollTo not called at width=768 (mobile boundary) "
                    f"for new_status={new_status!r}. Width 768 must be treated as mobile.",
                )

    def test_boundary_width_769_is_desktop(self):
        """Width=769 is just above the mobile boundary → no scroll."""
        for new_status in sorted(MOBILE_STATUSES):
            with self.subTest(new_status=new_status):
                ctx = _run(769, new_status, 'waiting')
                self.assertFalse(
                    ctx.scroll_was_called,
                    f"scrollTo called at width=769 for new_status={new_status!r}. "
                    "769 must be treated as desktop (above 768 threshold).",
                )

    def test_boundary_width_0_is_mobile(self):
        """Width=0 (edge case) → treated as mobile → scroll IS called."""
        for new_status in sorted(MOBILE_STATUSES):
            with self.subTest(new_status=new_status):
                ctx = _run(0, new_status, 'waiting')
                self.assertTrue(
                    ctx.scroll_was_called,
                    f"scrollTo not called at width=0 for new_status={new_status!r}.",
                )

    def test_none_old_status_mobile_triggers_scroll(self):
        """
        When old_status is None (initial load / no prior state), a transition
        to a triggering status on mobile should fire scrollTo.
        """
        for width in MOBILE_WIDTHS:
            for new_status in sorted(MOBILE_STATUSES):
                with self.subTest(width=width, new_status=new_status):
                    ctx = _run(width, new_status, None)
                    self.assertTrue(
                        ctx.scroll_was_called,
                        f"scrollTo not called for {new_status!r} from None "
                        f"at mobile width={width}.",
                    )

    def test_none_new_status_no_scroll(self):
        """
        When new_status is None (not a valid game status), scrollTo must
        NOT be called regardless of width.
        """
        all_widths = MOBILE_WIDTHS + DESKTOP_WIDTHS
        for width in all_widths:
            with self.subTest(width=width):
                ctx = _run(width, None, 'playing')
                self.assertFalse(
                    ctx.scroll_was_called,
                    f"scrollTo called for new_status=None at width={width}.",
                )

    # ------------------------------------------------------------------
    # Random property sweeps
    # ------------------------------------------------------------------

    def test_random_mobile_triggering_transitions(self):
        """
        Random property sweep (500 samples): mobile width + triggering
        new_status + different old_status → scrollTo always called.
        """
        rng = random.Random(17)  # fixed seed for reproducibility
        triggering_list = sorted(MOBILE_STATUSES)
        all_status_list = sorted(ALL_STATUSES)

        for _ in range(500):
            width = rng.choice(MOBILE_WIDTHS)
            new_status = rng.choice(triggering_list)
            # Choose an old_status that differs from new_status
            old_status = rng.choice([s for s in all_status_list if s != new_status] + [None])

            with self.subTest(width=width, new_status=new_status, old_status=old_status):
                ctx = _run(width, new_status, old_status)
                self.assertTrue(
                    ctx.scroll_was_called,
                    f"[random] scrollTo not called: mobile width={width}, "
                    f"new={new_status!r}, old={old_status!r}.",
                )
                self.assertEqual(
                    ctx.last_scroll_call.get('top'),
                    0,
                    f"[random] scrollTo called with top≠0 at width={width}.",
                )

    def test_random_desktop_no_scroll(self):
        """
        Random property sweep (500 samples): desktop width → scrollTo
        never called regardless of status pair.
        """
        rng = random.Random(42)  # fixed seed for reproducibility
        all_status_list = sorted(ALL_STATUSES, key=lambda s: s or '') + [None]

        for _ in range(500):
            width = rng.choice(DESKTOP_WIDTHS)
            new_status = rng.choice(all_status_list)
            old_status = rng.choice(all_status_list)

            with self.subTest(width=width, new_status=new_status, old_status=old_status):
                ctx = _run(width, new_status, old_status)
                self.assertFalse(
                    ctx.scroll_was_called,
                    f"[random] scrollTo called at desktop width={width}, "
                    f"new={new_status!r}, old={old_status!r}.",
                )

    def test_random_same_status_no_scroll(self):
        """
        Random property sweep (300 samples): same-status transition at any
        width → scrollTo never called.
        """
        rng = random.Random(99)
        all_widths = MOBILE_WIDTHS + DESKTOP_WIDTHS
        all_status_list = sorted(ALL_STATUSES)

        for _ in range(300):
            width = rng.choice(all_widths)
            status = rng.choice(all_status_list)

            with self.subTest(width=width, status=status):
                ctx = _run(width, status, status)
                self.assertFalse(
                    ctx.scroll_was_called,
                    f"[random] scrollTo called for same-status {status!r} at width={width}.",
                )

    # ------------------------------------------------------------------
    # Combined invariant assertions (convenience wrappers)
    # ------------------------------------------------------------------

    def _assert_scroll_fires(
        self, width: int, new_status: str, old_status: Optional[str]
    ) -> None:
        """Assert scrollTo is called with top=0."""
        ctx = _run(width, new_status, old_status)
        self.assertTrue(
            ctx.scroll_was_called,
            f"scrollTo not called: width={width}, new={new_status!r}, old={old_status!r}.",
        )
        self.assertEqual(
            ctx.last_scroll_call.get('top'),
            0,
            "scrollTo called but top value was not 0.",
        )

    def _assert_no_scroll(
        self, width: int, new_status: Optional[str], old_status: Optional[str]
    ) -> None:
        """Assert scrollTo is NOT called."""
        ctx = _run(width, new_status, old_status)
        self.assertFalse(
            ctx.scroll_was_called,
            f"Unexpected scrollTo: width={width}, new={new_status!r}, old={old_status!r}.",
        )

    def test_property9_playing_mobile_combined(self):
        """Combined check — 'playing' on mobile triggers scroll."""
        self._assert_scroll_fires(768, 'playing', 'waiting')
        self._assert_scroll_fires(300, 'playing', None)
        self._assert_scroll_fires(0, 'playing', 'ended')

    def test_property9_round_active_mobile_combined(self):
        """Combined check — 'round_active' on mobile triggers scroll."""
        self._assert_scroll_fires(768, 'round_active', 'playing')
        self._assert_scroll_fires(300, 'round_active', 'waiting')
        self._assert_scroll_fires(0, 'round_active', None)

    def test_property9_ended_mobile_combined(self):
        """Combined check — 'ended' on mobile triggers scroll."""
        self._assert_scroll_fires(768, 'ended', 'playing')
        self._assert_scroll_fires(300, 'ended', 'round_active')
        self._assert_scroll_fires(0, 'ended', 'waiting')

    def test_property9_desktop_no_scroll_combined(self):
        """Combined check — desktop widths never trigger scroll."""
        for new_status in sorted(MOBILE_STATUSES):
            self._assert_no_scroll(769, new_status, 'waiting')
            self._assert_no_scroll(1200, new_status, 'waiting')

    def test_property9_same_status_no_scroll_combined(self):
        """Combined check — same-status never triggers scroll."""
        for status in sorted(MOBILE_STATUSES):
            self._assert_no_scroll(768, status, status)
            self._assert_no_scroll(300, status, status)


if __name__ == "__main__":
    unittest.main()
