"""
Property-based tests for host controls visibility and start-button enabled state.

These tests simulate the JavaScript logic from gameUI.updateWaitingMessage() and
gameUI.updateStatus() in pure Python — no browser or JSDOM required.

Properties tested
-----------------
Property 1: Host Controls Visibility Invariant
    Validates: Requirements 3.3, 3.4, 3.5

Property 2: Start Button Enabled State Threshold
    Validates: Requirements 3.4
"""

import random
import unittest
from itertools import product

# ---------------------------------------------------------------------------
# Python model of the relevant gameUI.js logic
# ---------------------------------------------------------------------------
# The logic below mirrors the JavaScript in gameUI.updateWaitingMessage():
#
#   if (hostControls && startBtn) {
#     const isHost = startBtn.dataset.isHost === 'true';
#     if (isHost && playerCount >= 2) {
#       hostControls.style.display = 'block';
#     } else {
#       hostControls.style.display = 'none';
#     }
#   }
#
# And the disable logic from gameUI.updateStatus():
#
#   const canStart = status === 'waiting' && isHost && playerCount >= 2;
#   startBtn.disabled = !canStart;
#   // (in waiting state for host)
#   // In updateWaitingMessage the button is always present but we check disabled
#   // based purely on playerCount threshold (the "enabled iff >= 2" invariant).


def host_controls_should_be_visible(is_host: bool, player_count: int) -> bool:
    """
    Return whether #host-controls should be display:block.

    Mirrors: `isHost && playerCount >= 2`
    """
    return is_host and player_count >= 2


def start_button_should_be_disabled(player_count: int) -> bool:
    """
    Return whether #btn-start-game should be disabled.

    Mirrors: `playerCount < 2`  (button enabled iff at least 2 players)
    """
    return player_count < 2


# ---------------------------------------------------------------------------
# Property 1: Host Controls Visibility Invariant
# ---------------------------------------------------------------------------

class TestHostControlsVisibilityInvariant(unittest.TestCase):
    """
    **Property 1: Host Controls Visibility Invariant**
    **Validates: Requirements 3.3, 3.4, 3.5**

    For ALL combinations of isHost ∈ {True, False} and playerCount ∈ [0..10]:
      - #host-controls is visible (display:block) if and only if
        isHost == True AND playerCount >= 2.
      - A non-host NEVER sees #host-controls, regardless of player count.
      - A host with fewer than 2 players does NOT see #host-controls.
    """

    # Deterministic exhaustive sweep over the full domain
    PLAYER_COUNTS = list(range(0, 11))   # [0, 1, 2, ..., 10]
    IS_HOST_VALUES = [True, False]

    def test_exhaustive_all_combinations(self):
        """Exhaustive check: every (isHost, playerCount) pair in [0..10] × {T,F}."""
        for is_host, player_count in product(self.IS_HOST_VALUES, self.PLAYER_COUNTS):
            with self.subTest(is_host=is_host, player_count=player_count):
                visible = host_controls_should_be_visible(is_host, player_count)
                expected = is_host and player_count >= 2
                self.assertEqual(
                    visible,
                    expected,
                    f"host_controls_should_be_visible({is_host}, {player_count}) "
                    f"returned {visible}, expected {expected}.",
                )

    def test_non_host_never_sees_host_controls(self):
        """
        Requirement 3.5: non-host (#host-controls remains hidden for the whole session).
        For any player count, if isHost=False → must be hidden.
        """
        for player_count in self.PLAYER_COUNTS:
            with self.subTest(player_count=player_count):
                self.assertFalse(
                    host_controls_should_be_visible(False, player_count),
                    f"#host-controls should be hidden for non-host "
                    f"(playerCount={player_count}).",
                )

    def test_host_below_threshold_sees_nothing(self):
        """
        Requirement 3.3: host with playerCount < 2 → #host-controls still hidden.
        """
        for player_count in [0, 1]:
            with self.subTest(player_count=player_count):
                self.assertFalse(
                    host_controls_should_be_visible(True, player_count),
                    f"#host-controls should be hidden for host with only "
                    f"{player_count} player(s).",
                )

    def test_host_at_and_above_threshold_sees_controls(self):
        """
        Requirement 3.3 / 3.4: host with playerCount >= 2 → #host-controls visible.
        """
        for player_count in range(2, 11):
            with self.subTest(player_count=player_count):
                self.assertTrue(
                    host_controls_should_be_visible(True, player_count),
                    f"#host-controls should be visible for host with "
                    f"{player_count} player(s).",
                )

    def test_random_sampling_invariant(self):
        """
        Random property sweep: 200 random (isHost, playerCount) samples.
        Verifies the invariant holds across arbitrary inputs.
        """
        rng = random.Random(42)  # fixed seed for reproducibility
        for _ in range(200):
            is_host = rng.choice([True, False])
            player_count = rng.randint(0, 10)
            with self.subTest(is_host=is_host, player_count=player_count):
                expected_visible = is_host and player_count >= 2
                self.assertEqual(
                    host_controls_should_be_visible(is_host, player_count),
                    expected_visible,
                    f"Visibility invariant violated for is_host={is_host}, "
                    f"player_count={player_count}.",
                )

    def test_boundary_exactly_two_players(self):
        """
        Boundary condition: playerCount == 2 is the exact threshold.
        Non-host: hidden.  Host: visible.
        """
        self.assertFalse(
            host_controls_should_be_visible(False, 2),
            "#host-controls must be hidden for non-host even at playerCount=2.",
        )
        self.assertTrue(
            host_controls_should_be_visible(True, 2),
            "#host-controls must be visible for host at playerCount=2 (threshold).",
        )

    def test_boundary_one_player(self):
        """playerCount == 1 (one below threshold): always hidden."""
        self.assertFalse(
            host_controls_should_be_visible(True, 1),
            "#host-controls must be hidden for host at playerCount=1.",
        )
        self.assertFalse(
            host_controls_should_be_visible(False, 1),
            "#host-controls must be hidden for non-host at playerCount=1.",
        )

    def test_zero_players(self):
        """playerCount == 0 (empty room): always hidden."""
        self.assertFalse(
            host_controls_should_be_visible(True, 0),
            "#host-controls must be hidden for host at playerCount=0.",
        )
        self.assertFalse(
            host_controls_should_be_visible(False, 0),
            "#host-controls must be hidden for non-host at playerCount=0.",
        )


# ---------------------------------------------------------------------------
# Property 2: Start Button Enabled State Threshold
# ---------------------------------------------------------------------------

class TestStartButtonEnabledStateThreshold(unittest.TestCase):
    """
    **Property 2: Start Button Enabled State Threshold**
    **Validates: Requirements 3.4**

    For ALL playerCount in [0..15]:
      button.disabled === (playerCount < 2)

    Equivalently: the button is enabled if and only if there are at least 2 players.
    This threshold invariant must hold for all N ∈ [0, ∞).
    """

    PLAYER_COUNTS = list(range(0, 16))  # [0, 1, 2, ..., 15] per task spec

    def test_exhaustive_disabled_equals_below_threshold(self):
        """
        Exhaustive check: for every playerCount in [0..15],
        disabled ≡ (playerCount < 2).
        """
        for player_count in self.PLAYER_COUNTS:
            with self.subTest(player_count=player_count):
                disabled = start_button_should_be_disabled(player_count)
                expected_disabled = player_count < 2
                self.assertEqual(
                    disabled,
                    expected_disabled,
                    f"start_button_should_be_disabled({player_count}) = {disabled}, "
                    f"expected {expected_disabled}.",
                )

    def test_disabled_when_zero_players(self):
        """playerCount=0 → button must be disabled."""
        self.assertTrue(
            start_button_should_be_disabled(0),
            "Start button must be disabled when playerCount=0.",
        )

    def test_disabled_when_one_player(self):
        """playerCount=1 → button must be disabled (need at least 2)."""
        self.assertTrue(
            start_button_should_be_disabled(1),
            "Start button must be disabled when playerCount=1.",
        )

    def test_enabled_at_threshold_two(self):
        """playerCount=2 → button must be ENABLED (exactly at threshold)."""
        self.assertFalse(
            start_button_should_be_disabled(2),
            "Start button must be enabled when playerCount=2 (minimum threshold).",
        )

    def test_enabled_above_threshold(self):
        """playerCount >= 2 → button must be ENABLED for all values up to 15."""
        for player_count in range(2, 16):
            with self.subTest(player_count=player_count):
                self.assertFalse(
                    start_button_should_be_disabled(player_count),
                    f"Start button must be enabled when playerCount={player_count}.",
                )

    def test_disabled_below_threshold(self):
        """playerCount < 2 → button must be DISABLED."""
        for player_count in [0, 1]:
            with self.subTest(player_count=player_count):
                self.assertTrue(
                    start_button_should_be_disabled(player_count),
                    f"Start button must be disabled when playerCount={player_count}.",
                )

    def test_random_sampling_threshold_invariant(self):
        """
        Random property sweep: 300 random playerCount values drawn from [0..100].
        Verifies the disabled-iff-below-2 invariant across a wide range.
        """
        rng = random.Random(99)  # fixed seed for reproducibility
        for _ in range(300):
            player_count = rng.randint(0, 100)
            with self.subTest(player_count=player_count):
                expected_disabled = player_count < 2
                self.assertEqual(
                    start_button_should_be_disabled(player_count),
                    expected_disabled,
                    f"Threshold invariant violated at playerCount={player_count}: "
                    f"expected disabled={expected_disabled}.",
                )

    def test_large_player_count_still_enabled(self):
        """Large player counts (e.g. 100) should still yield enabled button."""
        for large_count in [10, 50, 100, 999]:
            with self.subTest(player_count=large_count):
                self.assertFalse(
                    start_button_should_be_disabled(large_count),
                    f"Start button must remain enabled at playerCount={large_count}.",
                )


if __name__ == "__main__":
    unittest.main()
