"""
Property-Based Test: Direct Leave for Terminal States
(Property 8 — Validates: Requirements 8.4)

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
        const confirmed = confirm('...');
        if (!confirmed) return;
      }

      await convex.mutate(api.rooms.leaveRoom, { ... });
      window.location.href = '/';
    });

Property 8: Direct Leave for Terminal States
─────────────────────────────────────────────
**For any** game status in ``{waiting, ended}``, clicking ``#btn-leave``
must trigger navigation to ``/`` directly **without** calling
``window.confirm``.

Validates: Requirements 8.4
"""

import random
import unittest
from dataclasses import dataclass, field
from typing import Optional

# ---------------------------------------------------------------------------
# Python model of the leave-button handler logic in gameController.js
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
            return  # Navigation and mutation are skipped

    # Direct leave — no confirm for non-active (terminal) statuses
    ctx.convex_mutate_leave_room()
    ctx.set_location_href('/')


# ---------------------------------------------------------------------------
# Property 8: Direct Leave for Terminal States
# ---------------------------------------------------------------------------

class TestDirectLeaveForTerminalStates(unittest.TestCase):
    """
    **Property 8: Direct Leave for Terminal States**
    **Validates: Requirements 8.4**

    WHILE حالة اللعبة ``waiting`` أو ``ended``، THE الضغط على ``#btn-leave``
    SHALL يُنفِّذ المغادرة مباشرةً دون نافذة تأكيد.

    For BOTH terminal statuses:
      1. ``window.confirm`` must NOT be called.
      2. Navigation to ``'/'`` MUST occur.
      3. ``convex.mutate(leaveRoom)`` MUST be called.
    """

    # The two terminal statuses under test (Req 8.4)
    TERMINAL_STATUSES = ['waiting', 'ended']

    # All known game statuses for exhaustive comparison tests
    ALL_STATUSES = sorted(ACTIVE_STATUSES | frozenset(TERMINAL_STATUSES))

    # -----------------------------------------------------------------------
    # Core: exhaustive check of the two terminal statuses
    # -----------------------------------------------------------------------

    def test_waiting_no_confirm_called(self):
        """
        status='waiting' → window.confirm must NOT be called.
        Validates: Requirement 8.4
        """
        ctx = FakeBrowserContext(game_state_status='waiting')
        simulate_leave_button_click(ctx)
        self.assertEqual(
            ctx.confirm_calls,
            [],
            "window.confirm() was called for status='waiting', but terminal states "
            "must leave without a confirmation dialog (Requirement 8.4).",
        )

    def test_waiting_navigates_to_home(self):
        """
        status='waiting' → navigation to '/' must occur.
        Validates: Requirement 8.4
        """
        ctx = FakeBrowserContext(game_state_status='waiting')
        simulate_leave_button_click(ctx)
        self.assertEqual(
            ctx.navigated_to,
            '/',
            f"Expected navigation to '/' for status='waiting', "
            f"but got: {ctx.navigated_to!r}",
        )

    def test_waiting_mutation_called(self):
        """
        status='waiting' → leaveRoom mutation must be called before navigating.
        Validates: Requirement 8.4 (complete leave execution)
        """
        ctx = FakeBrowserContext(game_state_status='waiting')
        simulate_leave_button_click(ctx)
        self.assertTrue(
            ctx.mutation_called,
            "convex.mutate(leaveRoom) was not called for status='waiting'.",
        )

    def test_ended_no_confirm_called(self):
        """
        status='ended' → window.confirm must NOT be called.
        Validates: Requirement 8.4
        """
        ctx = FakeBrowserContext(game_state_status='ended')
        simulate_leave_button_click(ctx)
        self.assertEqual(
            ctx.confirm_calls,
            [],
            "window.confirm() was called for status='ended', but terminal states "
            "must leave without a confirmation dialog (Requirement 8.4).",
        )

    def test_ended_navigates_to_home(self):
        """
        status='ended' → navigation to '/' must occur.
        Validates: Requirement 8.4
        """
        ctx = FakeBrowserContext(game_state_status='ended')
        simulate_leave_button_click(ctx)
        self.assertEqual(
            ctx.navigated_to,
            '/',
            f"Expected navigation to '/' for status='ended', "
            f"but got: {ctx.navigated_to!r}",
        )

    def test_ended_mutation_called(self):
        """
        status='ended' → leaveRoom mutation must be called.
        Validates: Requirement 8.4
        """
        ctx = FakeBrowserContext(game_state_status='ended')
        simulate_leave_button_click(ctx)
        self.assertTrue(
            ctx.mutation_called,
            "convex.mutate(leaveRoom) was not called for status='ended'.",
        )

    # -----------------------------------------------------------------------
    # Exhaustive sweep: both terminal statuses together
    # -----------------------------------------------------------------------

    def test_exhaustive_terminal_statuses_no_confirm(self):
        """
        Exhaustive check: for EVERY terminal status, window.confirm is never called.
        """
        for status in self.TERMINAL_STATUSES:
            with self.subTest(status=status):
                ctx = FakeBrowserContext(game_state_status=status)
                simulate_leave_button_click(ctx)
                self.assertEqual(
                    ctx.confirm_calls,
                    [],
                    f"window.confirm() was unexpectedly called for status={status!r}.",
                )

    def test_exhaustive_terminal_statuses_navigation_occurs(self):
        """
        Exhaustive check: for EVERY terminal status, navigation to '/' occurs.
        """
        for status in self.TERMINAL_STATUSES:
            with self.subTest(status=status):
                ctx = FakeBrowserContext(game_state_status=status)
                simulate_leave_button_click(ctx)
                self.assertEqual(
                    ctx.navigated_to,
                    '/',
                    f"Navigation to '/' did not occur for status={status!r}.",
                )

    def test_exhaustive_terminal_statuses_mutation_called(self):
        """
        Exhaustive check: for EVERY terminal status, leaveRoom mutation is called.
        """
        for status in self.TERMINAL_STATUSES:
            with self.subTest(status=status):
                ctx = FakeBrowserContext(game_state_status=status)
                simulate_leave_button_click(ctx)
                self.assertTrue(
                    ctx.mutation_called,
                    f"leaveRoom mutation was not called for status={status!r}.",
                )

    # -----------------------------------------------------------------------
    # Contrast: active statuses DO call confirm (Property 7 boundary check)
    # -----------------------------------------------------------------------

    def test_active_statuses_do_call_confirm(self):
        """
        Sanity / contrast check: for every active status, confirm IS called.
        This ensures the direct-leave path is exclusive to terminal statuses.
        Validates the boundary between Property 7 and Property 8.
        """
        for status in sorted(ACTIVE_STATUSES):
            with self.subTest(status=status):
                ctx = FakeBrowserContext(
                    game_state_status=status,
                    confirm_return_value=True,   # user confirms → still leaves
                )
                simulate_leave_button_click(ctx)
                self.assertGreater(
                    len(ctx.confirm_calls),
                    0,
                    f"window.confirm() was NOT called for active status={status!r}. "
                    "Active-game leave must always request confirmation.",
                )

    def test_active_statuses_confirm_false_no_navigation(self):
        """
        Contrast: for active statuses, when confirm returns False, navigation
        must NOT happen.  This ensures the terminal-status direct-leave path
        is not accidentally triggered for active games.
        """
        for status in sorted(ACTIVE_STATUSES):
            with self.subTest(status=status):
                ctx = FakeBrowserContext(
                    game_state_status=status,
                    confirm_return_value=False,   # user cancels
                )
                simulate_leave_button_click(ctx)
                self.assertIsNone(
                    ctx.navigated_to,
                    f"Navigation occurred despite confirm=False for active "
                    f"status={status!r}.",
                )

    # -----------------------------------------------------------------------
    # Edge cases: None / unknown status
    # -----------------------------------------------------------------------

    def test_none_status_direct_leave(self):
        """
        When window.__lastGameState is None / undefined (no state yet),
        the status is falsy and not in ACTIVE_STATUSES → direct leave, no confirm.

        This matches JS: ``window.__lastGameState?.status`` → undefined,
        which is not in activeStatuses.includes(undefined) → false.
        """
        ctx = FakeBrowserContext(game_state_status=None)
        simulate_leave_button_click(ctx)
        self.assertEqual(
            ctx.confirm_calls,
            [],
            "window.confirm() should not be called when game_state is None.",
        )
        self.assertEqual(
            ctx.navigated_to,
            '/',
            "Navigation to '/' should occur when game_state is None.",
        )

    def test_unknown_status_direct_leave(self):
        """
        An unrecognised status string (not in active list) should behave like
        a terminal state — direct leave without confirmation.
        """
        ctx = FakeBrowserContext(game_state_status='unknown_future_status')
        simulate_leave_button_click(ctx)
        self.assertEqual(
            ctx.confirm_calls,
            [],
            "window.confirm() should not be called for an unknown/unrecognised status.",
        )
        self.assertEqual(
            ctx.navigated_to,
            '/',
            "Navigation to '/' should occur for an unknown/unrecognised status.",
        )

    # -----------------------------------------------------------------------
    # Random property sweep: 500 random terminal-status samples
    # -----------------------------------------------------------------------

    def test_random_sampling_terminal_statuses(self):
        """
        Random property sweep: 500 random samples from the terminal-status set.
        Verifies the invariant holds consistently.
        """
        rng = random.Random(84)   # fixed seed for reproducibility
        terminal_list = list(TERMINAL_STATUSES)
        for _ in range(500):
            status = rng.choice(terminal_list)
            with self.subTest(status=status):
                ctx = FakeBrowserContext(game_state_status=status)
                simulate_leave_button_click(ctx)
                self.assertEqual(
                    ctx.confirm_calls,
                    [],
                    f"window.confirm() called for terminal status={status!r} "
                    f"during random sweep.",
                )
                self.assertEqual(
                    ctx.navigated_to,
                    '/',
                    f"Navigation to '/' did not occur for terminal "
                    f"status={status!r} during random sweep.",
                )

    # -----------------------------------------------------------------------
    # Combined direct-leave invariant assertion
    # -----------------------------------------------------------------------

    def _assert_direct_leave_invariant(self, status: str) -> None:
        """
        Helper: run the leave handler for *status* and assert the three
        direct-leave invariants from Property 8:
          1. confirm NOT called
          2. navigation to '/' occurred
          3. leaveRoom mutation was called
        """
        ctx = FakeBrowserContext(game_state_status=status)
        simulate_leave_button_click(ctx)
        self.assertEqual(
            ctx.confirm_calls, [],
            f"[{status}] window.confirm() must not be called for terminal status.",
        )
        self.assertEqual(
            ctx.navigated_to, '/',
            f"[{status}] navigation to '/' must occur for terminal status.",
        )
        self.assertTrue(
            ctx.mutation_called,
            f"[{status}] leaveRoom mutation must be called for terminal status.",
        )

    def test_property8_waiting_combined(self):
        """Combined Property 8 invariant check for status='waiting'."""
        self._assert_direct_leave_invariant('waiting')

    def test_property8_ended_combined(self):
        """Combined Property 8 invariant check for status='ended'."""
        self._assert_direct_leave_invariant('ended')


if __name__ == "__main__":
    unittest.main()
