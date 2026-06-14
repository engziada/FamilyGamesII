"""
Property-Based Test: Leave Confirmation Required During Active Game
(Property 7 — Validates: Requirements 8.1, 8.2, 8.3)

Tests the leave-button handler logic from ``gameController.js``
``wireCommonButtons()`` in pure Python — no browser or JSDOM required.

The handler logic being modelled:

    leaveBtn.addEventListener('click', async () => {
      const activeStatuses = [
        'playing', 'round_active', 'thinking', 'asking',
        'buzzed', 'validating', 'scoring'
      ];
      const currentStatus = window.__lastGameState?.status;

      if (activeStatuses.includes(currentStatus)) {
        const confirmed = confirm(
          'أنت في منتصف لعبة! المغادرة الآن قد تؤثر على بقية اللاعبين. هل تريد المغادرة؟'
        );
        if (!confirmed) return;  // ← no mutation, no navigation
      }

      await convex.mutate(api.rooms.leaveRoom, { ... });
      window.location.href = '/';
    });

Property 7: Leave Confirmation Required During Active Game
──────────────────────────────────────────────────────────
**For any** game status in
``{playing, round_active, thinking, asking, buzzed, validating, scoring}``,
clicking ``#btn-leave`` must invoke a confirmation dialog before any
navigation or room-leave mutation occurs.  The mutation and navigation must
not execute if confirmation is denied.

Validates: Requirements 8.1, 8.2, 8.3
"""

import random
import unittest
from dataclasses import dataclass, field
from typing import Optional

# ---------------------------------------------------------------------------
# Python model of the leave-button handler logic in gameController.js
# (shared with test_direct_leave_property.py — duplicated here so each
#  test module is self-contained and runnable independently)
# ---------------------------------------------------------------------------

ACTIVE_STATUSES = frozenset([
    'playing',
    'round_active',
    'thinking',
    'asking',
    'buzzed',
    'validating',
    'scoring',
])

TERMINAL_STATUSES = frozenset(['waiting', 'ended'])


@dataclass
class FakeBrowserContext:
    """
    Simulates the browser context used by the leave handler:

    - ``game_state_status``: mirrors ``window.__lastGameState?.status``
    - ``confirm_calls``: list of messages passed to ``window.confirm()``
    - ``confirm_return_value``: value returned by the mock confirm dialog
    - ``navigated_to``: last value set on ``window.location.href``
    - ``mutation_called``: whether ``convex.mutate(leaveRoom)`` was called
    """
    game_state_status: Optional[str] = None
    confirm_return_value: bool = True
    confirm_calls: list = field(default_factory=list)
    navigated_to: Optional[str] = None
    mutation_called: bool = False

    def window_confirm(self, message: str) -> bool:
        """Mock for ``window.confirm()``."""
        self.confirm_calls.append(message)
        return self.confirm_return_value

    def convex_mutate_leave_room(self):
        """Mock for ``convex.mutate(api.rooms.leaveRoom, ...)``."""
        self.mutation_called = True

    def set_location_href(self, href: str):
        """Mock for ``window.location.href = href``."""
        self.navigated_to = href


def simulate_leave_button_click(ctx: FakeBrowserContext) -> None:
    """
    Python model of the async leave-button click handler in gameController.js.

    Mirrors exactly:

        const activeStatuses = [...];
        const currentStatus = window.__lastGameState?.status;

        if (activeStatuses.includes(currentStatus)) {
            const confirmed = confirm('...');
            if (!confirmed) return;
        }

        await convex.mutate(api.rooms.leaveRoom, { ... });
        window.location.href = '/';
    """
    current_status = ctx.game_state_status

    if current_status in ACTIVE_STATUSES:
        confirmed = ctx.window_confirm(
            'أنت في منتصف لعبة! المغادرة الآن قد تؤثر على بقية اللاعبين. هل تريد المغادرة؟'
        )
        if not confirmed:
            return  # ← no mutation, no navigation (Req 8.3)

    # Reached only when: status is terminal  OR  status is active and confirmed
    ctx.convex_mutate_leave_room()
    ctx.set_location_href('/')


# ---------------------------------------------------------------------------
# Property 7: Leave Confirmation Required During Active Game
# ---------------------------------------------------------------------------

class TestLeaveConfirmationDuringActiveGame(unittest.TestCase):
    """
    **Property 7: Leave Confirmation Required During Active Game**
    **Validates: Requirements 8.1, 8.2, 8.3**

    WHEN يضغط اللاعب على ``#btn-leave`` وحالة اللعبة نشطة، THE واجهة
    المستخدم SHALL تعرض نافذة تأكيد.  إذا رفض المستخدم، SHALL لا تُنفَّذ
    mutation أو navigation.
    """

    # The seven active statuses under test
    ACTIVE_STATUSES_LIST = sorted(ACTIVE_STATUSES)

    # -----------------------------------------------------------------------
    # Core: confirm=False → mutation and navigation MUST be blocked
    # -----------------------------------------------------------------------

    def test_playing_confirm_false_no_mutation(self):
        """
        status='playing', confirm=False → convex.mutate must NOT be called.
        Validates: Requirement 8.3
        """
        ctx = FakeBrowserContext(
            game_state_status='playing', confirm_return_value=False
        )
        simulate_leave_button_click(ctx)
        self.assertFalse(
            ctx.mutation_called,
            "convex.mutate(leaveRoom) was called despite confirm=False "
            "for status='playing' (Requirement 8.3).",
        )

    def test_playing_confirm_false_no_navigation(self):
        """
        status='playing', confirm=False → navigation must NOT occur.
        Validates: Requirement 8.3
        """
        ctx = FakeBrowserContext(
            game_state_status='playing', confirm_return_value=False
        )
        simulate_leave_button_click(ctx)
        self.assertIsNone(
            ctx.navigated_to,
            "Navigation occurred despite confirm=False for status='playing' "
            "(Requirement 8.3).",
        )

    def test_playing_confirm_false_confirm_was_called(self):
        """
        status='playing', confirm=False → window.confirm must still be called once.
        Validates: Requirement 8.1
        """
        ctx = FakeBrowserContext(
            game_state_status='playing', confirm_return_value=False
        )
        simulate_leave_button_click(ctx)
        self.assertEqual(
            len(ctx.confirm_calls),
            1,
            "window.confirm() was not called exactly once for status='playing' "
            "(Requirement 8.1).",
        )

    # -----------------------------------------------------------------------
    # Core: confirm=True → mutation and navigation MUST proceed
    # -----------------------------------------------------------------------

    def test_playing_confirm_true_mutation_called(self):
        """
        status='playing', confirm=True → convex.mutate must be called.
        Validates: Requirement 8.2
        """
        ctx = FakeBrowserContext(
            game_state_status='playing', confirm_return_value=True
        )
        simulate_leave_button_click(ctx)
        self.assertTrue(
            ctx.mutation_called,
            "convex.mutate(leaveRoom) was not called despite confirm=True "
            "for status='playing' (Requirement 8.2).",
        )

    def test_playing_confirm_true_navigation_occurs(self):
        """
        status='playing', confirm=True → navigation to '/' must occur.
        Validates: Requirement 8.2
        """
        ctx = FakeBrowserContext(
            game_state_status='playing', confirm_return_value=True
        )
        simulate_leave_button_click(ctx)
        self.assertEqual(
            ctx.navigated_to,
            '/',
            f"Navigation to '/' did not occur despite confirm=True "
            f"for status='playing' (Requirement 8.2), "
            f"got: {ctx.navigated_to!r}",
        )

    # -----------------------------------------------------------------------
    # Exhaustive sweep: all 7 active statuses with confirm=False
    # -----------------------------------------------------------------------

    def test_exhaustive_active_statuses_confirm_false_no_mutation(self):
        """
        Exhaustive check: for EVERY active status with confirm=False,
        convex.mutate must NOT be called.
        Validates: Requirement 8.3
        """
        for status in self.ACTIVE_STATUSES_LIST:
            with self.subTest(status=status):
                ctx = FakeBrowserContext(
                    game_state_status=status, confirm_return_value=False
                )
                simulate_leave_button_click(ctx)
                self.assertFalse(
                    ctx.mutation_called,
                    f"[{status}] convex.mutate() was called despite confirm=False "
                    f"(Requirement 8.3).",
                )

    def test_exhaustive_active_statuses_confirm_false_no_navigation(self):
        """
        Exhaustive check: for EVERY active status with confirm=False,
        navigation must NOT occur.
        Validates: Requirement 8.3
        """
        for status in self.ACTIVE_STATUSES_LIST:
            with self.subTest(status=status):
                ctx = FakeBrowserContext(
                    game_state_status=status, confirm_return_value=False
                )
                simulate_leave_button_click(ctx)
                self.assertIsNone(
                    ctx.navigated_to,
                    f"[{status}] Navigation occurred despite confirm=False "
                    f"(Requirement 8.3).",
                )

    def test_exhaustive_active_statuses_confirm_called_once(self):
        """
        Exhaustive check: for EVERY active status, window.confirm is called
        exactly once regardless of the return value.
        Validates: Requirement 8.1
        """
        for confirm_value in (True, False):
            for status in self.ACTIVE_STATUSES_LIST:
                with self.subTest(status=status, confirm_return=confirm_value):
                    ctx = FakeBrowserContext(
                        game_state_status=status,
                        confirm_return_value=confirm_value,
                    )
                    simulate_leave_button_click(ctx)
                    self.assertEqual(
                        len(ctx.confirm_calls),
                        1,
                        f"[{status}] window.confirm() was not called exactly once "
                        f"(called {len(ctx.confirm_calls)} times). "
                        f"Requirement 8.1 requires exactly one confirmation dialog.",
                    )

    def test_exhaustive_active_statuses_confirm_true_mutation_called(self):
        """
        Exhaustive check: for EVERY active status with confirm=True,
        convex.mutate MUST be called.
        Validates: Requirement 8.2
        """
        for status in self.ACTIVE_STATUSES_LIST:
            with self.subTest(status=status):
                ctx = FakeBrowserContext(
                    game_state_status=status, confirm_return_value=True
                )
                simulate_leave_button_click(ctx)
                self.assertTrue(
                    ctx.mutation_called,
                    f"[{status}] convex.mutate() was not called despite confirm=True "
                    f"(Requirement 8.2).",
                )

    def test_exhaustive_active_statuses_confirm_true_navigation_occurs(self):
        """
        Exhaustive check: for EVERY active status with confirm=True,
        navigation to '/' MUST occur.
        Validates: Requirement 8.2
        """
        for status in self.ACTIVE_STATUSES_LIST:
            with self.subTest(status=status):
                ctx = FakeBrowserContext(
                    game_state_status=status, confirm_return_value=True
                )
                simulate_leave_button_click(ctx)
                self.assertEqual(
                    ctx.navigated_to,
                    '/',
                    f"[{status}] Navigation to '/' did not occur despite confirm=True "
                    f"(Requirement 8.2), got: {ctx.navigated_to!r}",
                )

    # -----------------------------------------------------------------------
    # Confirm message content check (Req 8.1 — message must be meaningful)
    # -----------------------------------------------------------------------

    def test_confirm_message_is_arabic_warning(self):
        """
        The confirmation message must be non-empty and contain Arabic text
        warning the player about leaving mid-game.
        Validates: Requirement 8.1
        """
        ctx = FakeBrowserContext(
            game_state_status='playing', confirm_return_value=False
        )
        simulate_leave_button_click(ctx)
        self.assertEqual(len(ctx.confirm_calls), 1)
        message = ctx.confirm_calls[0]
        self.assertIsInstance(message, str)
        self.assertGreater(
            len(message), 0,
            "Confirmation dialog message must not be empty (Requirement 8.1).",
        )
        # The message must reference the game impact (Arabic key phrases)
        self.assertIn(
            'لعبة',
            message,
            "Confirmation message must mention 'لعبة' (game) to warn the player "
            "(Requirement 8.1).",
        )

    # -----------------------------------------------------------------------
    # Random property sweep: 500 random samples from active statuses, confirm=False
    # -----------------------------------------------------------------------

    def test_random_sampling_active_statuses_confirm_false_blocks_mutation_and_navigation(self):
        """
        Random property sweep: 500 random samples from the 7 active statuses
        with confirm_return_value=False.

        Invariant (Property 7):
          • window.confirm MUST be called exactly once.
          • convex.mutate MUST NOT be called.
          • Navigation MUST NOT occur.

        Validates: Requirements 8.1, 8.3
        """
        rng = random.Random(42)  # fixed seed for reproducibility
        active_list = sorted(ACTIVE_STATUSES)
        for i in range(500):
            status = rng.choice(active_list)
            with self.subTest(sample=i, status=status):
                ctx = FakeBrowserContext(
                    game_state_status=status, confirm_return_value=False
                )
                simulate_leave_button_click(ctx)

                # window.confirm MUST have been called exactly once
                self.assertEqual(
                    len(ctx.confirm_calls),
                    1,
                    f"[sample {i}, status={status!r}] "
                    f"window.confirm() must be called exactly once (Req 8.1).",
                )

                # mutation MUST NOT have been called
                self.assertFalse(
                    ctx.mutation_called,
                    f"[sample {i}, status={status!r}] "
                    f"convex.mutate() must not run when confirm=False (Req 8.3).",
                )

                # navigation MUST NOT have occurred
                self.assertIsNone(
                    ctx.navigated_to,
                    f"[sample {i}, status={status!r}] "
                    f"Navigation must not occur when confirm=False (Req 8.3).",
                )

    # -----------------------------------------------------------------------
    # Random property sweep: 500 samples with confirm=True → must proceed
    # -----------------------------------------------------------------------

    def test_random_sampling_active_statuses_confirm_true_proceeds(self):
        """
        Random property sweep: 500 random samples from the 7 active statuses
        with confirm_return_value=True.

        Invariant: after confirmation, mutation AND navigation must both occur.

        Validates: Requirement 8.2
        """
        rng = random.Random(99)  # different seed from the False sweep
        active_list = sorted(ACTIVE_STATUSES)
        for i in range(500):
            status = rng.choice(active_list)
            with self.subTest(sample=i, status=status):
                ctx = FakeBrowserContext(
                    game_state_status=status, confirm_return_value=True
                )
                simulate_leave_button_click(ctx)

                self.assertTrue(
                    ctx.mutation_called,
                    f"[sample {i}, status={status!r}] "
                    f"convex.mutate() must run when confirm=True (Req 8.2).",
                )
                self.assertEqual(
                    ctx.navigated_to,
                    '/',
                    f"[sample {i}, status={status!r}] "
                    f"Navigation to '/' must occur when confirm=True (Req 8.2), "
                    f"got: {ctx.navigated_to!r}",
                )

    # -----------------------------------------------------------------------
    # Boundary: terminal statuses must NOT trigger confirm
    # (contrast / boundary check against Property 8)
    # -----------------------------------------------------------------------

    def test_terminal_statuses_do_not_call_confirm(self):
        """
        Boundary check: terminal statuses ('waiting', 'ended') must NOT
        call window.confirm — direct leave only.
        This ensures the confirmation guard is exclusive to active statuses.
        Validates the boundary between Property 7 and Property 8.
        """
        for status in sorted(TERMINAL_STATUSES):
            with self.subTest(status=status):
                ctx = FakeBrowserContext(game_state_status=status)
                simulate_leave_button_click(ctx)
                self.assertEqual(
                    ctx.confirm_calls,
                    [],
                    f"window.confirm() was unexpectedly called for terminal "
                    f"status={status!r}. Terminal states must leave directly.",
                )

    # -----------------------------------------------------------------------
    # Combined invariant helper
    # -----------------------------------------------------------------------

    def _assert_active_confirm_false_invariant(self, status: str) -> None:
        """
        Helper: run the leave handler for active *status* with confirm=False
        and assert all three Property 7 invariants:
          1. window.confirm WAS called exactly once
          2. convex.mutate was NOT called
          3. navigation did NOT occur
        """
        ctx = FakeBrowserContext(
            game_state_status=status, confirm_return_value=False
        )
        simulate_leave_button_click(ctx)

        self.assertEqual(
            len(ctx.confirm_calls),
            1,
            f"[{status}] window.confirm() must be called exactly once "
            f"(Requirement 8.1).",
        )
        self.assertFalse(
            ctx.mutation_called,
            f"[{status}] convex.mutate() must not run when confirm=False "
            f"(Requirement 8.3).",
        )
        self.assertIsNone(
            ctx.navigated_to,
            f"[{status}] Navigation must not occur when confirm=False "
            f"(Requirement 8.3).",
        )

    def test_property7_playing_combined(self):
        """Combined Property 7 invariant check for status='playing'."""
        self._assert_active_confirm_false_invariant('playing')

    def test_property7_round_active_combined(self):
        """Combined Property 7 invariant check for status='round_active'."""
        self._assert_active_confirm_false_invariant('round_active')

    def test_property7_thinking_combined(self):
        """Combined Property 7 invariant check for status='thinking'."""
        self._assert_active_confirm_false_invariant('thinking')

    def test_property7_asking_combined(self):
        """Combined Property 7 invariant check for status='asking'."""
        self._assert_active_confirm_false_invariant('asking')

    def test_property7_buzzed_combined(self):
        """Combined Property 7 invariant check for status='buzzed'."""
        self._assert_active_confirm_false_invariant('buzzed')

    def test_property7_validating_combined(self):
        """Combined Property 7 invariant check for status='validating'."""
        self._assert_active_confirm_false_invariant('validating')

    def test_property7_scoring_combined(self):
        """Combined Property 7 invariant check for status='scoring'."""
        self._assert_active_confirm_false_invariant('scoring')


if __name__ == "__main__":
    unittest.main()
