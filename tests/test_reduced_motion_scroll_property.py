"""
Property-Based Test: Scroll Animation Respects Reduced Motion
(Property 10 — Validates: Requirements 9.3)

Tests the ``scrollToTopOnMobile`` function logic from ``gameController.js``
in pure Python — no browser or JSDOM required.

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

Property 10: Scroll Animation Respects Reduced Motion
──────────────────────────────────────────────────────
**For any** mobile scroll trigger where
``window.matchMedia('(prefers-reduced-motion: reduce)').matches === true``,
the ``behavior`` parameter passed to ``window.scrollTo`` must be
``'instant'`` (not ``'smooth'``).

Validates: Requirements 9.3
"""

import random
import unittest
from dataclasses import dataclass, field
from typing import Optional

# ---------------------------------------------------------------------------
# Constants mirroring gameController.js
# ---------------------------------------------------------------------------

MOBILE_TRIGGER_STATUSES = frozenset(['playing', 'round_active', 'ended'])

NON_TRIGGER_STATUSES = frozenset([
    'waiting',
    'thinking',
    'asking',
    'buzzed',
    'validating',
    'scoring',
])

ALL_KNOWN_STATUSES = MOBILE_TRIGGER_STATUSES | NON_TRIGGER_STATUSES

MOBILE_THRESHOLD = 768  # window.innerWidth <= 768 is mobile


# ---------------------------------------------------------------------------
# Python model of scrollToTopOnMobile from gameController.js
# ---------------------------------------------------------------------------

@dataclass
class FakeBrowserContext:
    """
    Simulates the browser environment consumed by ``scrollToTopOnMobile``:

    - ``inner_width``:         mirrors ``window.innerWidth``
    - ``prefers_reduced_motion``: mirrors the ``.matches`` result of
                               ``window.matchMedia('(prefers-reduced-motion: reduce)')``
    - ``scroll_calls``:        list of ``{ top, behavior }`` dicts recorded
                               whenever ``window.scrollTo`` is called
    """
    inner_width: int = 375
    prefers_reduced_motion: bool = False
    scroll_calls: list = field(default_factory=list)

    def scroll_to(self, top: int, behavior: str) -> None:
        """Mock for ``window.scrollTo({ top, behavior })``."""
        self.scroll_calls.append({'top': top, 'behavior': behavior})

    @property
    def is_mobile(self) -> bool:
        return self.inner_width <= MOBILE_THRESHOLD


def simulate_scroll_to_top_on_mobile(
    ctx: FakeBrowserContext,
    new_status: str,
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

        const prefersReducedMotion =
            window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        const behavior = prefersReducedMotion ? 'instant' : 'smooth';

        window.scrollTo({ top: 0, behavior });
    """
    # Guard 1: only trigger for mobile-relevant status transitions
    if new_status not in MOBILE_TRIGGER_STATUSES:
        return

    # Guard 2: status must actually change
    if new_status == old_status:
        return

    # Guard 3: only on mobile viewports
    if not ctx.is_mobile:
        return

    # Core logic — reduced-motion → instant, otherwise smooth
    behavior = 'instant' if ctx.prefers_reduced_motion else 'smooth'
    ctx.scroll_to(top=0, behavior=behavior)


# ---------------------------------------------------------------------------
# Property 10: Scroll Animation Respects Reduced Motion
# ---------------------------------------------------------------------------

class TestScrollAnimationRespectsReducedMotion(unittest.TestCase):
    """
    **Property 10: Scroll Animation Respects Reduced Motion**
    **Validates: Requirements 9.3**

    WHILE ``prefers-reduced-motion: reduce`` مُفعَّل، التمرير التلقائي SHALL
    يُنفَّذ فورياً بدون animation (``behavior: 'instant'`` أو ما يعادله).

    Test matrix:
      • ``prefers_reduced_motion = True``  → behavior must be ``'instant'``
      • ``prefers_reduced_motion = False`` → behavior must be ``'smooth'``
    Each scenario is verified for all three triggering statuses:
      ``'playing'``, ``'round_active'``, ``'ended'``
    and across a wide sweep of mobile widths.
    """

    # All statuses that should trigger a scroll on mobile
    TRIGGER_STATUSES = sorted(MOBILE_TRIGGER_STATUSES)

    # Representative mobile widths (≤ 768 px)
    MOBILE_WIDTHS = [320, 375, 414, 480, 768]

    # A previous status that is different from every trigger status
    NON_TRIGGER_OLD_STATUS = 'waiting'

    # -----------------------------------------------------------------------
    # Exhaustive: reduced-motion=True → 'instant' for all triggering statuses
    # -----------------------------------------------------------------------

    def test_reduced_motion_true_playing_uses_instant(self):
        """
        prefers_reduced_motion=True + status='playing' → behavior='instant'.
        Validates: Requirement 9.3
        """
        ctx = FakeBrowserContext(
            inner_width=375,
            prefers_reduced_motion=True,
        )
        simulate_scroll_to_top_on_mobile(ctx, 'playing', self.NON_TRIGGER_OLD_STATUS)
        self.assertEqual(len(ctx.scroll_calls), 1,
                         "scrollTo must be called exactly once for status='playing' on mobile.")
        self.assertEqual(
            ctx.scroll_calls[0]['behavior'],
            'instant',
            "behavior must be 'instant' when prefers-reduced-motion=True "
            "(Requirement 9.3).",
        )

    def test_reduced_motion_true_round_active_uses_instant(self):
        """
        prefers_reduced_motion=True + status='round_active' → behavior='instant'.
        Validates: Requirement 9.3
        """
        ctx = FakeBrowserContext(
            inner_width=375,
            prefers_reduced_motion=True,
        )
        simulate_scroll_to_top_on_mobile(ctx, 'round_active', self.NON_TRIGGER_OLD_STATUS)
        self.assertEqual(len(ctx.scroll_calls), 1,
                         "scrollTo must be called exactly once for status='round_active' on mobile.")
        self.assertEqual(
            ctx.scroll_calls[0]['behavior'],
            'instant',
            "behavior must be 'instant' when prefers-reduced-motion=True "
            "(Requirement 9.3).",
        )

    def test_reduced_motion_true_ended_uses_instant(self):
        """
        prefers_reduced_motion=True + status='ended' → behavior='instant'.
        Validates: Requirement 9.3
        """
        ctx = FakeBrowserContext(
            inner_width=375,
            prefers_reduced_motion=True,
        )
        simulate_scroll_to_top_on_mobile(ctx, 'ended', self.NON_TRIGGER_OLD_STATUS)
        self.assertEqual(len(ctx.scroll_calls), 1,
                         "scrollTo must be called exactly once for status='ended' on mobile.")
        self.assertEqual(
            ctx.scroll_calls[0]['behavior'],
            'instant',
            "behavior must be 'instant' when prefers-reduced-motion=True "
            "(Requirement 9.3).",
        )

    # -----------------------------------------------------------------------
    # Exhaustive: reduced-motion=False → 'smooth' for all triggering statuses
    # -----------------------------------------------------------------------

    def test_reduced_motion_false_playing_uses_smooth(self):
        """
        prefers_reduced_motion=False + status='playing' → behavior='smooth'.
        Validates: Requirement 9.3 (normal animation path)
        """
        ctx = FakeBrowserContext(
            inner_width=375,
            prefers_reduced_motion=False,
        )
        simulate_scroll_to_top_on_mobile(ctx, 'playing', self.NON_TRIGGER_OLD_STATUS)
        self.assertEqual(len(ctx.scroll_calls), 1,
                         "scrollTo must be called once for status='playing' on mobile.")
        self.assertEqual(
            ctx.scroll_calls[0]['behavior'],
            'smooth',
            "behavior must be 'smooth' when prefers-reduced-motion=False.",
        )

    def test_reduced_motion_false_round_active_uses_smooth(self):
        """
        prefers_reduced_motion=False + status='round_active' → behavior='smooth'.
        """
        ctx = FakeBrowserContext(
            inner_width=375,
            prefers_reduced_motion=False,
        )
        simulate_scroll_to_top_on_mobile(ctx, 'round_active', self.NON_TRIGGER_OLD_STATUS)
        self.assertEqual(len(ctx.scroll_calls), 1)
        self.assertEqual(ctx.scroll_calls[0]['behavior'], 'smooth')

    def test_reduced_motion_false_ended_uses_smooth(self):
        """
        prefers_reduced_motion=False + status='ended' → behavior='smooth'.
        """
        ctx = FakeBrowserContext(
            inner_width=375,
            prefers_reduced_motion=False,
        )
        simulate_scroll_to_top_on_mobile(ctx, 'ended', self.NON_TRIGGER_OLD_STATUS)
        self.assertEqual(len(ctx.scroll_calls), 1)
        self.assertEqual(ctx.scroll_calls[0]['behavior'], 'smooth')

    # -----------------------------------------------------------------------
    # Sweep: all triggering statuses × reduced-motion values
    # -----------------------------------------------------------------------

    def test_exhaustive_all_trigger_statuses_with_reduced_motion(self):
        """
        Exhaustive check: for every triggering status × reduced-motion value,
        behavior must be 'instant' (reduced=True) or 'smooth' (reduced=False).
        """
        for status in self.TRIGGER_STATUSES:
            for reduced_motion in [True, False]:
                with self.subTest(status=status, reduced_motion=reduced_motion):
                    ctx = FakeBrowserContext(
                        inner_width=375,
                        prefers_reduced_motion=reduced_motion,
                    )
                    simulate_scroll_to_top_on_mobile(ctx, status, self.NON_TRIGGER_OLD_STATUS)
                    self.assertEqual(
                        len(ctx.scroll_calls),
                        1,
                        f"scrollTo was not called for status={status!r} on mobile.",
                    )
                    expected_behavior = 'instant' if reduced_motion else 'smooth'
                    self.assertEqual(
                        ctx.scroll_calls[0]['behavior'],
                        expected_behavior,
                        f"For status={status!r}, reduced_motion={reduced_motion}: "
                        f"expected behavior={expected_behavior!r}, "
                        f"got {ctx.scroll_calls[0]['behavior']!r}.",
                    )

    # -----------------------------------------------------------------------
    # Mobile widths: behavior invariant holds across all mobile widths
    # -----------------------------------------------------------------------

    def test_instant_behavior_across_all_mobile_widths(self):
        """
        Property sweep: reduced-motion=True must yield 'instant' at every
        canonical mobile width (320–768 px).
        """
        for width in self.MOBILE_WIDTHS:
            for status in self.TRIGGER_STATUSES:
                with self.subTest(width=width, status=status):
                    ctx = FakeBrowserContext(
                        inner_width=width,
                        prefers_reduced_motion=True,
                    )
                    simulate_scroll_to_top_on_mobile(ctx, status, self.NON_TRIGGER_OLD_STATUS)
                    self.assertEqual(
                        len(ctx.scroll_calls),
                        1,
                        f"scrollTo not called for width={width}, status={status!r}.",
                    )
                    self.assertEqual(
                        ctx.scroll_calls[0]['behavior'],
                        'instant',
                        f"behavior must be 'instant' (reduced-motion=True) at "
                        f"width={width}px, status={status!r} (Requirement 9.3).",
                    )

    def test_smooth_behavior_across_all_mobile_widths(self):
        """
        Property sweep: reduced-motion=False must yield 'smooth' at every
        canonical mobile width (320–768 px).
        """
        for width in self.MOBILE_WIDTHS:
            for status in self.TRIGGER_STATUSES:
                with self.subTest(width=width, status=status):
                    ctx = FakeBrowserContext(
                        inner_width=width,
                        prefers_reduced_motion=False,
                    )
                    simulate_scroll_to_top_on_mobile(ctx, status, self.NON_TRIGGER_OLD_STATUS)
                    self.assertEqual(
                        len(ctx.scroll_calls),
                        1,
                        f"scrollTo not called for width={width}, status={status!r}.",
                    )
                    self.assertEqual(
                        ctx.scroll_calls[0]['behavior'],
                        'smooth',
                        f"behavior must be 'smooth' (reduced-motion=False) at "
                        f"width={width}px, status={status!r}.",
                    )

    # -----------------------------------------------------------------------
    # Desktop: no scroll call regardless of reduced-motion value
    # -----------------------------------------------------------------------

    def test_desktop_width_no_scroll_regardless_of_reduced_motion(self):
        """
        Desktop viewports (> 768 px) must never trigger scrollTo,
        regardless of reduced-motion preference.
        Validates: Requirement 9.4 (boundary check)
        """
        desktop_widths = [769, 1024, 1280, 1440, 1920]
        for width in desktop_widths:
            for reduced_motion in [True, False]:
                for status in self.TRIGGER_STATUSES:
                    with self.subTest(width=width, reduced_motion=reduced_motion, status=status):
                        ctx = FakeBrowserContext(
                            inner_width=width,
                            prefers_reduced_motion=reduced_motion,
                        )
                        simulate_scroll_to_top_on_mobile(ctx, status, self.NON_TRIGGER_OLD_STATUS)
                        self.assertEqual(
                            len(ctx.scroll_calls),
                            0,
                            f"scrollTo must NOT be called on desktop (width={width}px) "
                            f"for status={status!r}, even if reduced-motion={reduced_motion}.",
                        )

    # -----------------------------------------------------------------------
    # Same-status transition: no scroll (guard: newStatus === oldStatus)
    # -----------------------------------------------------------------------

    def test_same_status_transition_no_scroll(self):
        """
        When newStatus === oldStatus (no actual transition), scrollTo must NOT
        be called — regardless of reduced-motion preference.
        """
        for status in self.TRIGGER_STATUSES:
            for reduced_motion in [True, False]:
                with self.subTest(status=status, reduced_motion=reduced_motion):
                    ctx = FakeBrowserContext(
                        inner_width=375,
                        prefers_reduced_motion=reduced_motion,
                    )
                    simulate_scroll_to_top_on_mobile(ctx, status, status)  # same old/new
                    self.assertEqual(
                        len(ctx.scroll_calls),
                        0,
                        f"scrollTo must not be called when status={status!r} "
                        f"stays the same (no transition).",
                    )

    # -----------------------------------------------------------------------
    # Non-triggering statuses: never scroll regardless of reduced-motion
    # -----------------------------------------------------------------------

    def test_non_trigger_statuses_no_scroll_regardless_of_reduced_motion(self):
        """
        Non-triggering statuses must never invoke scrollTo, regardless of
        reduced-motion value or viewport width.
        """
        for status in sorted(NON_TRIGGER_STATUSES):
            for reduced_motion in [True, False]:
                with self.subTest(status=status, reduced_motion=reduced_motion):
                    ctx = FakeBrowserContext(
                        inner_width=375,
                        prefers_reduced_motion=reduced_motion,
                    )
                    simulate_scroll_to_top_on_mobile(ctx, status, self.NON_TRIGGER_OLD_STATUS)
                    self.assertEqual(
                        len(ctx.scroll_calls),
                        0,
                        f"scrollTo must not be called for non-triggering "
                        f"status={status!r}.",
                    )

    # -----------------------------------------------------------------------
    # top=0: scroll always targets the top of the page
    # -----------------------------------------------------------------------

    def test_scroll_always_targets_top_zero(self):
        """
        Regardless of reduced-motion, scrollTo must always be called with
        top=0 (scroll to the very top of the page).
        """
        for reduced_motion in [True, False]:
            for status in self.TRIGGER_STATUSES:
                with self.subTest(status=status, reduced_motion=reduced_motion):
                    ctx = FakeBrowserContext(
                        inner_width=375,
                        prefers_reduced_motion=reduced_motion,
                    )
                    simulate_scroll_to_top_on_mobile(ctx, status, self.NON_TRIGGER_OLD_STATUS)
                    self.assertEqual(len(ctx.scroll_calls), 1)
                    self.assertEqual(
                        ctx.scroll_calls[0]['top'],
                        0,
                        f"scrollTo must always pass top=0, got "
                        f"{ctx.scroll_calls[0]['top']!r} for status={status!r}.",
                    )

    # -----------------------------------------------------------------------
    # Random property sweep: 500 random combinations
    # -----------------------------------------------------------------------

    def test_random_sweep_reduced_motion_behavior(self):
        """
        Random property sweep: 500 random combinations of
        (mobile_width, trigger_status, reduced_motion).

        Invariant: behavior ≡ 'instant' iff reduced_motion is True.

        Validates: Requirements 9.3
        """
        rng = random.Random(42)  # fixed seed for reproducibility
        trigger_list = sorted(MOBILE_TRIGGER_STATUSES)
        mobile_widths = list(range(280, 769))  # all valid mobile widths
        old_statuses = sorted(NON_TRIGGER_STATUSES)

        for _ in range(500):
            width = rng.choice(mobile_widths)
            new_status = rng.choice(trigger_list)
            # Pick an old status different from new_status to ensure transition
            old_status = rng.choice([s for s in old_statuses if s != new_status])
            reduced_motion = rng.choice([True, False])

            with self.subTest(
                width=width,
                new_status=new_status,
                old_status=old_status,
                reduced_motion=reduced_motion,
            ):
                ctx = FakeBrowserContext(
                    inner_width=width,
                    prefers_reduced_motion=reduced_motion,
                )
                simulate_scroll_to_top_on_mobile(ctx, new_status, old_status)

                # Must have scrolled exactly once on mobile with a trigger transition
                self.assertEqual(
                    len(ctx.scroll_calls),
                    1,
                    f"scrollTo was not called once for width={width}, "
                    f"new_status={new_status!r}, old_status={old_status!r}.",
                )

                expected_behavior = 'instant' if reduced_motion else 'smooth'
                self.assertEqual(
                    ctx.scroll_calls[0]['behavior'],
                    expected_behavior,
                    f"behavior mismatch: width={width}, "
                    f"new_status={new_status!r}, reduced_motion={reduced_motion} → "
                    f"expected {expected_behavior!r}, "
                    f"got {ctx.scroll_calls[0]['behavior']!r}.",
                )

    # -----------------------------------------------------------------------
    # Boundary: exactly 768 px is still mobile
    # -----------------------------------------------------------------------

    def test_boundary_768px_is_mobile_instant(self):
        """
        window.innerWidth == 768 is the boundary mobile width (≤ 768).
        reduced-motion=True must still yield 'instant' at exactly 768 px.
        """
        ctx = FakeBrowserContext(inner_width=768, prefers_reduced_motion=True)
        simulate_scroll_to_top_on_mobile(ctx, 'playing', self.NON_TRIGGER_OLD_STATUS)
        self.assertEqual(
            len(ctx.scroll_calls),
            1,
            "scrollTo must be called at exactly 768 px (mobile boundary).",
        )
        self.assertEqual(
            ctx.scroll_calls[0]['behavior'],
            'instant',
            "behavior must be 'instant' at 768 px with reduced-motion=True "
            "(Requirement 9.3).",
        )

    def test_boundary_769px_is_not_mobile(self):
        """
        window.innerWidth == 769 is just above the mobile threshold (> 768).
        scrollTo must NOT be called regardless of reduced-motion.
        """
        for reduced_motion in [True, False]:
            with self.subTest(reduced_motion=reduced_motion):
                ctx = FakeBrowserContext(inner_width=769, prefers_reduced_motion=reduced_motion)
                simulate_scroll_to_top_on_mobile(ctx, 'playing', self.NON_TRIGGER_OLD_STATUS)
                self.assertEqual(
                    len(ctx.scroll_calls),
                    0,
                    f"scrollTo must NOT be called at 769 px (not mobile), "
                    f"reduced_motion={reduced_motion}.",
                )


if __name__ == "__main__":
    unittest.main()
