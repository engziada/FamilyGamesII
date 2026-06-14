"""
Property-Based Test: Vote Count Display for Multi-Player Games
(Property 13 — Validates: Requirements 10.5)

Tests the vote-count rendering logic extracted from
``busCompleteRenderer.js`` → ``renderValidation()`` in pure Python —
no browser or JSDOM required.

The JavaScript snippet being modelled (from renderValidation):

    const voteCount = _validationState.votes[voteKey] || {};
    const validCount   = Object.values(voteCount).filter(v => v === true).length;
    const invalidCount = Object.values(voteCount).filter(v => v === false).length;
    const voteCounts = _validationState.playerCount > 2
      ? `<span class="vote-valid ms-2">✓ ${validCount}</span>`
        + `<span class="vote-invalid ms-1">✗ ${invalidCount}</span>`
      : '';

Property 13: Vote Count Display for Multi-Player Games
──────────────────────────────────────────────────────
**For any** game state where ``playerCount > 2`` and the game is in
``validating`` status, every rendered validation card must contain
**both** a ``.vote-valid`` count element **and** a ``.vote-invalid``
count element showing the respective vote tallies.

Conversely, when ``playerCount <= 2``, those spans must NOT be rendered.

Validates: Requirements 10.5
"""

import random
import re
import unittest
from dataclasses import dataclass, field
from itertools import product
from typing import Dict, Optional

# ---------------------------------------------------------------------------
# Python model of _validationState and the vote-count rendering fragment
# ---------------------------------------------------------------------------

@dataclass
class ValidationState:
    """
    Python equivalent of the ``_validationState`` object in
    ``busCompleteRenderer.js``.

    votes: { answerKey: { playerName: bool } }
    playerCount: number of players in the game
    """
    votes: Dict[str, Dict[str, bool]] = field(default_factory=dict)
    player_count: int = 0


def render_vote_counts_fragment(
    state: ValidationState,
    vote_key: str,
) -> str:
    """
    Python model of the vote-count fragment produced by renderValidation().

    Mirrors exactly:

        const voteCount    = _validationState.votes[voteKey] || {};
        const validCount   = Object.values(voteCount).filter(v => v === true).length;
        const invalidCount = Object.values(voteCount).filter(v => v === false).length;
        const voteCounts   = _validationState.playerCount > 2
          ? `<span class="vote-valid ms-2">✓ ${validCount}</span>`
            + `<span class="vote-invalid ms-1">✗ ${invalidCount}</span>`
          : '';

    Returns the rendered HTML fragment (empty string or two span tags).
    """
    vote_count: Dict[str, bool] = state.votes.get(vote_key, {})
    valid_count = sum(1 for v in vote_count.values() if v is True)
    invalid_count = sum(1 for v in vote_count.values() if v is False)

    if state.player_count > 2:
        return (
            f'<span class="vote-valid ms-2">✓ {valid_count}</span>'
            f'<span class="vote-invalid ms-1">✗ {invalid_count}</span>'
        )
    return ''


# ---------------------------------------------------------------------------
# HTML-assertion helpers
# ---------------------------------------------------------------------------

def _has_vote_valid_span(html: str) -> bool:
    """Return True if the HTML contains a <span class="vote-valid ..."> element."""
    return bool(re.search(r'<span[^>]*class="[^"]*vote-valid[^"]*"', html))


def _has_vote_invalid_span(html: str) -> bool:
    """Return True if the HTML contains a <span class="vote-invalid ..."> element."""
    return bool(re.search(r'<span[^>]*class="[^"]*vote-invalid[^"]*"', html))


def _extract_valid_count(html: str) -> Optional[int]:
    """Extract the integer count from a vote-valid span, or None if absent."""
    m = re.search(r'<span[^>]*class="[^"]*vote-valid[^"]*">✓\s*(\d+)</span>', html)
    return int(m.group(1)) if m else None


def _extract_invalid_count(html: str) -> Optional[int]:
    """Extract the integer count from a vote-invalid span, or None if absent."""
    m = re.search(r'<span[^>]*class="[^"]*vote-invalid[^"]*">✗\s*(\d+)</span>', html)
    return int(m.group(1)) if m else None


# ---------------------------------------------------------------------------
# Helpers for building test data
# ---------------------------------------------------------------------------

# Canonical player-name list used in deterministic tests
PLAYER_NAMES = ['أحمد', 'فاطمة', 'محمد', 'سارة', 'خالد', 'منى', 'يوسف', 'نور']


def _make_state(
    player_count: int,
    vote_key: str,
    votes: Optional[Dict[str, bool]] = None,
) -> ValidationState:
    """Build a ValidationState with the given player count and votes for vote_key."""
    state = ValidationState(player_count=player_count)
    if votes is not None:
        state.votes[vote_key] = votes
    return state


def _count_votes(votes: Dict[str, bool]):
    """Return (valid_count, invalid_count) for a vote dict."""
    valid = sum(1 for v in votes.values() if v is True)
    invalid = sum(1 for v in votes.values() if v is False)
    return valid, invalid


# ---------------------------------------------------------------------------
# Property 13 Tests
# ---------------------------------------------------------------------------

class TestVoteCountDisplayMultiPlayerRequired(unittest.TestCase):
    """
    **Property 13: Vote Count Display for Multi-Player Games**
    **Validates: Requirements 10.5**

    INVARIANT A — Multi-player (playerCount > 2):
    Every rendered card fragment MUST contain:
      • a <span class="vote-valid ..."> element
      • a <span class="vote-invalid ..."> element
    """

    # ------------------------------------------------------------------
    # Basic presence checks for playerCount > 2
    # ------------------------------------------------------------------

    def test_both_spans_present_three_players_no_votes(self):
        """playerCount=3, no votes → both spans must be present (counts = 0)."""
        state = _make_state(3, 'key1')
        html = render_vote_counts_fragment(state, 'key1')

        self.assertTrue(
            _has_vote_valid_span(html),
            "vote-valid span must appear for playerCount=3 with no votes.",
        )
        self.assertTrue(
            _has_vote_invalid_span(html),
            "vote-invalid span must appear for playerCount=3 with no votes.",
        )

    def test_both_spans_present_four_players_all_valid(self):
        """playerCount=4, all votes valid → both spans present, valid=4, invalid=0."""
        votes = {p: True for p in PLAYER_NAMES[:4]}
        state = _make_state(4, 'k', votes)
        html = render_vote_counts_fragment(state, 'k')

        self.assertTrue(_has_vote_valid_span(html))
        self.assertTrue(_has_vote_invalid_span(html))
        self.assertEqual(_extract_valid_count(html), 4)
        self.assertEqual(_extract_invalid_count(html), 0)

    def test_both_spans_present_five_players_all_invalid(self):
        """playerCount=5, all votes invalid → valid=0, invalid=5."""
        votes = {p: False for p in PLAYER_NAMES[:5]}
        state = _make_state(5, 'k', votes)
        html = render_vote_counts_fragment(state, 'k')

        self.assertTrue(_has_vote_valid_span(html))
        self.assertTrue(_has_vote_invalid_span(html))
        self.assertEqual(_extract_valid_count(html), 0)
        self.assertEqual(_extract_invalid_count(html), 5)

    def test_both_spans_present_mixed_votes(self):
        """playerCount=6, mixed votes → counts reflect actual distribution."""
        votes = {
            PLAYER_NAMES[0]: True,
            PLAYER_NAMES[1]: False,
            PLAYER_NAMES[2]: True,
            PLAYER_NAMES[3]: True,
            PLAYER_NAMES[4]: False,
            PLAYER_NAMES[5]: False,
        }
        state = _make_state(6, 'k', votes)
        html = render_vote_counts_fragment(state, 'k')

        self.assertTrue(_has_vote_valid_span(html))
        self.assertTrue(_has_vote_invalid_span(html))
        self.assertEqual(_extract_valid_count(html), 3)
        self.assertEqual(_extract_invalid_count(html), 3)

    # ------------------------------------------------------------------
    # Boundary: playerCount == 3 (just above threshold)
    # ------------------------------------------------------------------

    def test_exactly_three_players_shows_vote_counts(self):
        """
        playerCount=3 is just above the '> 2' threshold — spans MUST appear.
        Boundary condition for Requirement 10.5.
        """
        votes = {PLAYER_NAMES[0]: True, PLAYER_NAMES[1]: False}
        state = _make_state(3, 'boundary_key', votes)
        html = render_vote_counts_fragment(state, 'boundary_key')

        self.assertTrue(
            _has_vote_valid_span(html),
            "vote-valid span must appear at playerCount=3 (boundary).",
        )
        self.assertTrue(
            _has_vote_invalid_span(html),
            "vote-invalid span must appear at playerCount=3 (boundary).",
        )

    # ------------------------------------------------------------------
    # Exhaustive sweep: playerCounts [3..10] × vote distributions
    # ------------------------------------------------------------------

    def test_exhaustive_player_counts_above_threshold(self):
        """
        Exhaustive: for playerCount ∈ [3..10] and a sample vote dict,
        both vote-count spans must always be present.
        """
        for player_count in range(3, 11):
            # Sample votes for half the players
            num_voters = player_count // 2
            votes = {PLAYER_NAMES[i % len(PLAYER_NAMES)]: (i % 2 == 0)
                     for i in range(num_voters)}
            state = _make_state(player_count, 'k', votes)
            html = render_vote_counts_fragment(state, 'k')

            with self.subTest(player_count=player_count, num_voters=num_voters):
                self.assertTrue(
                    _has_vote_valid_span(html),
                    f"vote-valid span missing at playerCount={player_count}.",
                )
                self.assertTrue(
                    _has_vote_invalid_span(html),
                    f"vote-invalid span missing at playerCount={player_count}.",
                )

    # ------------------------------------------------------------------
    # Zero-votes edge case: both spans at 0 when no one has voted yet
    # ------------------------------------------------------------------

    def test_zero_votes_spans_still_rendered_when_multi_player(self):
        """
        playerCount=4, no votes cast yet → spans must appear with count=0.
        Ensures the UI initializes vote displays even before voting begins.
        """
        state = _make_state(4, 'empty_key')   # no votes dict
        html = render_vote_counts_fragment(state, 'empty_key')

        self.assertTrue(
            _has_vote_valid_span(html),
            "vote-valid span must appear even with zero votes (playerCount=4).",
        )
        self.assertTrue(
            _has_vote_invalid_span(html),
            "vote-invalid span must appear even with zero votes (playerCount=4).",
        )
        self.assertEqual(
            _extract_valid_count(html), 0,
            "valid count must be 0 when no votes cast.",
        )
        self.assertEqual(
            _extract_invalid_count(html), 0,
            "invalid count must be 0 when no votes cast.",
        )

    # ------------------------------------------------------------------
    # Partial-votes edge case
    # ------------------------------------------------------------------

    def test_partial_votes_counts_are_accurate(self):
        """
        playerCount=5, only 2 of 5 players voted → counts reflect only cast votes.
        """
        votes = {PLAYER_NAMES[0]: True, PLAYER_NAMES[1]: False}
        state = _make_state(5, 'partial', votes)
        html = render_vote_counts_fragment(state, 'partial')

        self.assertTrue(_has_vote_valid_span(html))
        self.assertTrue(_has_vote_invalid_span(html))
        self.assertEqual(_extract_valid_count(html), 1)
        self.assertEqual(_extract_invalid_count(html), 1)

    # ------------------------------------------------------------------
    # Full-votes edge case: all players voted
    # ------------------------------------------------------------------

    def test_full_votes_all_valid(self):
        """All 6 players voted valid → valid=6, invalid=0."""
        n = 6
        votes = {PLAYER_NAMES[i]: True for i in range(n)}
        state = _make_state(n, 'full_valid', votes)
        html = render_vote_counts_fragment(state, 'full_valid')

        self.assertTrue(_has_vote_valid_span(html))
        self.assertTrue(_has_vote_invalid_span(html))
        self.assertEqual(_extract_valid_count(html), n)
        self.assertEqual(_extract_invalid_count(html), 0)

    def test_full_votes_all_invalid(self):
        """All 4 players voted invalid → valid=0, invalid=4."""
        n = 4
        votes = {PLAYER_NAMES[i]: False for i in range(n)}
        state = _make_state(n, 'full_invalid', votes)
        html = render_vote_counts_fragment(state, 'full_invalid')

        self.assertTrue(_has_vote_valid_span(html))
        self.assertTrue(_has_vote_invalid_span(html))
        self.assertEqual(_extract_valid_count(html), 0)
        self.assertEqual(_extract_invalid_count(html), n)

    def test_full_votes_mixed(self):
        """5 players: 3 valid, 2 invalid → verify exact counts."""
        votes = {
            PLAYER_NAMES[0]: True,
            PLAYER_NAMES[1]: True,
            PLAYER_NAMES[2]: True,
            PLAYER_NAMES[3]: False,
            PLAYER_NAMES[4]: False,
        }
        state = _make_state(5, 'mixed_full', votes)
        html = render_vote_counts_fragment(state, 'mixed_full')

        self.assertTrue(_has_vote_valid_span(html))
        self.assertTrue(_has_vote_invalid_span(html))
        self.assertEqual(_extract_valid_count(html), 3)
        self.assertEqual(_extract_invalid_count(html), 2)

    # ------------------------------------------------------------------
    # Multiple answer keys — each card renders its own counts independently
    # ------------------------------------------------------------------

    def test_multiple_answer_keys_independent_counts(self):
        """
        Multiple answer keys in the same ValidationState must each render
        their own independent vote counts correctly.
        """
        state = ValidationState(player_count=4)
        state.votes['key1'] = {PLAYER_NAMES[0]: True, PLAYER_NAMES[1]: True}
        state.votes['key2'] = {PLAYER_NAMES[0]: False, PLAYER_NAMES[1]: False, PLAYER_NAMES[2]: False}

        html1 = render_vote_counts_fragment(state, 'key1')
        html2 = render_vote_counts_fragment(state, 'key2')

        # key1: 2 valid, 0 invalid
        self.assertEqual(_extract_valid_count(html1), 2)
        self.assertEqual(_extract_invalid_count(html1), 0)

        # key2: 0 valid, 3 invalid
        self.assertEqual(_extract_valid_count(html2), 0)
        self.assertEqual(_extract_invalid_count(html2), 3)

    def test_key_not_in_votes_produces_zero_counts(self):
        """
        If vote_key is not present in state.votes at all (no votes yet),
        both counts must be 0 — mirrors `|| {}` fallback in JS.
        """
        state = ValidationState(player_count=5)  # no votes at all
        html = render_vote_counts_fragment(state, 'nonexistent_key')

        self.assertTrue(_has_vote_valid_span(html))
        self.assertTrue(_has_vote_invalid_span(html))
        self.assertEqual(_extract_valid_count(html), 0)
        self.assertEqual(_extract_invalid_count(html), 0)


class TestVoteCountDisplaySuppressedForFewPlayers(unittest.TestCase):
    """
    **Property 13 (inverse): Vote Count Spans Must NOT Appear When playerCount ≤ 2**

    For playerCount ∈ {0, 1, 2}, the HTML fragment must be empty — no
    vote-count spans are rendered at all.

    Validates: Requirements 10.5 (by negation — only show when > 2 players)
    """

    def test_player_count_zero_no_spans(self):
        """playerCount=0 → no vote spans (edge case: empty room)."""
        state = _make_state(0, 'k', {PLAYER_NAMES[0]: True})
        html = render_vote_counts_fragment(state, 'k')

        self.assertEqual(html, '', "No vote-count HTML should be rendered for playerCount=0.")
        self.assertFalse(_has_vote_valid_span(html))
        self.assertFalse(_has_vote_invalid_span(html))

    def test_player_count_one_no_spans(self):
        """playerCount=1 → no vote spans."""
        state = _make_state(1, 'k', {PLAYER_NAMES[0]: True})
        html = render_vote_counts_fragment(state, 'k')

        self.assertEqual(html, '', "No vote-count HTML should be rendered for playerCount=1.")
        self.assertFalse(_has_vote_valid_span(html))
        self.assertFalse(_has_vote_invalid_span(html))

    def test_player_count_two_no_spans(self):
        """
        playerCount=2 is exactly AT the threshold — must produce NO spans.
        The condition is strict: playerCount > 2, so 2 must be excluded.
        """
        state = _make_state(2, 'k', {PLAYER_NAMES[0]: True, PLAYER_NAMES[1]: False})
        html = render_vote_counts_fragment(state, 'k')

        self.assertEqual(
            html, '',
            "playerCount=2 is the boundary: vote-count spans must NOT be rendered "
            "(condition is strictly > 2).",
        )
        self.assertFalse(
            _has_vote_valid_span(html),
            "vote-valid span must NOT appear at playerCount=2.",
        )
        self.assertFalse(
            _has_vote_invalid_span(html),
            "vote-invalid span must NOT appear at playerCount=2.",
        )

    def test_player_count_two_boundary_exhaustive_votes(self):
        """
        playerCount=2 with various vote distributions — always empty HTML.
        """
        vote_scenarios = [
            {},
            {PLAYER_NAMES[0]: True},
            {PLAYER_NAMES[0]: False},
            {PLAYER_NAMES[0]: True, PLAYER_NAMES[1]: True},
            {PLAYER_NAMES[0]: False, PLAYER_NAMES[1]: False},
            {PLAYER_NAMES[0]: True, PLAYER_NAMES[1]: False},
        ]
        for votes in vote_scenarios:
            with self.subTest(votes=votes):
                state = _make_state(2, 'k', votes if votes else None)
                html = render_vote_counts_fragment(state, 'k')
                self.assertEqual(
                    html, '',
                    f"playerCount=2 must yield empty HTML regardless of votes. "
                    f"votes={votes}",
                )

    def test_exhaustive_player_counts_at_or_below_threshold(self):
        """
        For playerCount ∈ [0, 1, 2], vote-count spans must never appear.
        """
        for player_count in [0, 1, 2]:
            votes = {PLAYER_NAMES[i]: (i % 2 == 0) for i in range(player_count)}
            state = _make_state(player_count, 'k', votes if votes else None)
            html = render_vote_counts_fragment(state, 'k')

            with self.subTest(player_count=player_count):
                self.assertEqual(
                    html, '',
                    f"HTML must be empty for playerCount={player_count}.",
                )
                self.assertFalse(
                    _has_vote_valid_span(html),
                    f"vote-valid span must be absent at playerCount={player_count}.",
                )
                self.assertFalse(
                    _has_vote_invalid_span(html),
                    f"vote-invalid span must be absent at playerCount={player_count}.",
                )


class TestVoteCountDisplayBoundary(unittest.TestCase):
    """
    **Property 13: Boundary Conditions at playerCount == 3 (threshold)**

    playerCount=2 → suppressed (tested above)
    playerCount=3 → displayed (first value that triggers the condition)
    """

    def test_threshold_transition_two_to_three(self):
        """
        Same vote data, same key:
        - playerCount=2 → empty string
        - playerCount=3 → non-empty HTML with both spans
        This validates the strict > 2 boundary.
        """
        votes = {PLAYER_NAMES[0]: True, PLAYER_NAMES[1]: False}

        state_2 = _make_state(2, 'k', votes)
        state_3 = _make_state(3, 'k', votes)

        html_2 = render_vote_counts_fragment(state_2, 'k')
        html_3 = render_vote_counts_fragment(state_3, 'k')

        self.assertEqual(html_2, '', "playerCount=2 must produce empty HTML.")
        self.assertTrue(
            _has_vote_valid_span(html_3),
            "playerCount=3 must produce a vote-valid span.",
        )
        self.assertTrue(
            _has_vote_invalid_span(html_3),
            "playerCount=3 must produce a vote-invalid span.",
        )

    def test_boundary_count_accuracy_at_three(self):
        """playerCount=3, 1 valid + 1 invalid → counts match exactly."""
        votes = {PLAYER_NAMES[0]: True, PLAYER_NAMES[1]: False}
        state = _make_state(3, 'k', votes)
        html = render_vote_counts_fragment(state, 'k')

        self.assertEqual(_extract_valid_count(html), 1)
        self.assertEqual(_extract_invalid_count(html), 1)


class TestVoteCountDisplayCountAccuracy(unittest.TestCase):
    """
    **Property 13: Vote Count Accuracy**

    For playerCount > 2, the rendered counts must exactly match the number
    of True/False values in the votes dict for that key.
    """

    def test_count_accuracy_exhaustive_vote_distributions(self):
        """
        Exhaustive check: for playerCount=4 and all combinations of
        0-4 valid/invalid votes (where total ≤ 4), counts are accurate.
        """
        for num_valid in range(5):
            for num_invalid in range(5 - num_valid):
                votes = {}
                for i in range(num_valid):
                    votes[f'p_valid_{i}'] = True
                for i in range(num_invalid):
                    votes[f'p_invalid_{i}'] = False

                state = _make_state(4, 'k', votes)
                html = render_vote_counts_fragment(state, 'k')

                with self.subTest(num_valid=num_valid, num_invalid=num_invalid):
                    self.assertEqual(
                        _extract_valid_count(html), num_valid,
                        f"valid count mismatch: expected {num_valid}, "
                        f"votes={votes}",
                    )
                    self.assertEqual(
                        _extract_invalid_count(html), num_invalid,
                        f"invalid count mismatch: expected {num_invalid}, "
                        f"votes={votes}",
                    )

    def test_only_true_votes_counted_as_valid(self):
        """
        Only votes where value is True count towards validCount.
        False votes must not inflate validCount.
        """
        votes = {
            PLAYER_NAMES[0]: False,
            PLAYER_NAMES[1]: False,
            PLAYER_NAMES[2]: False,
        }
        state = _make_state(4, 'k', votes)
        html = render_vote_counts_fragment(state, 'k')

        self.assertEqual(_extract_valid_count(html), 0,
                         "valid count must be 0 when all votes are False.")
        self.assertEqual(_extract_invalid_count(html), 3,
                         "invalid count must be 3 when all votes are False.")

    def test_only_false_votes_counted_as_invalid(self):
        """
        Only votes where value is False count towards invalidCount.
        True votes must not inflate invalidCount.
        """
        votes = {
            PLAYER_NAMES[0]: True,
            PLAYER_NAMES[1]: True,
            PLAYER_NAMES[2]: True,
        }
        state = _make_state(4, 'k', votes)
        html = render_vote_counts_fragment(state, 'k')

        self.assertEqual(_extract_valid_count(html), 3,
                         "valid count must be 3 when all votes are True.")
        self.assertEqual(_extract_invalid_count(html), 0,
                         "invalid count must be 0 when all votes are True.")


class TestVoteCountDisplayRandomSweep(unittest.TestCase):
    """
    **Property 13: Random Property Sweep**
    **Validates: Requirements 10.5**

    Generate random vote data with playerCount > 2 and verify both
    vote-count spans are always present with accurate tallies.
    """

    def test_random_multi_player_always_both_spans(self):
        """
        500 random samples with playerCount ∈ [3..10] and random vote
        distributions → both vote-count spans are always present.
        """
        rng = random.Random(42)  # fixed seed for reproducibility
        all_player_names = PLAYER_NAMES

        for _ in range(500):
            player_count = rng.randint(3, 10)
            vote_key = f'p{rng.randint(0, 4)}|cat{rng.randint(0, 3)}'
            num_voters = rng.randint(0, player_count)
            voters = rng.sample(all_player_names, min(num_voters, len(all_player_names)))
            votes = {name: rng.choice([True, False]) for name in voters}

            state = _make_state(player_count, vote_key, votes if votes else None)
            html = render_vote_counts_fragment(state, vote_key)

            expected_valid, expected_invalid = _count_votes(votes)

            with self.subTest(
                player_count=player_count,
                num_voters=num_voters,
            ):
                self.assertTrue(
                    _has_vote_valid_span(html),
                    f"[random] vote-valid span missing: "
                    f"playerCount={player_count}, votes={votes}",
                )
                self.assertTrue(
                    _has_vote_invalid_span(html),
                    f"[random] vote-invalid span missing: "
                    f"playerCount={player_count}, votes={votes}",
                )
                self.assertEqual(
                    _extract_valid_count(html),
                    expected_valid,
                    f"[random] valid count mismatch: expected {expected_valid}, "
                    f"playerCount={player_count}, votes={votes}",
                )
                self.assertEqual(
                    _extract_invalid_count(html),
                    expected_invalid,
                    f"[random] invalid count mismatch: expected {expected_invalid}, "
                    f"playerCount={player_count}, votes={votes}",
                )

    def test_random_few_players_never_shows_spans(self):
        """
        500 random samples with playerCount ∈ [0..2] → vote-count spans
        are NEVER rendered.
        """
        rng = random.Random(99)  # fixed seed for reproducibility
        all_player_names = PLAYER_NAMES

        for _ in range(500):
            player_count = rng.randint(0, 2)
            vote_key = f'p{rng.randint(0, 4)}|cat{rng.randint(0, 3)}'
            num_voters = rng.randint(0, 2)
            voters = rng.sample(all_player_names, min(num_voters, len(all_player_names)))
            votes = {name: rng.choice([True, False]) for name in voters}

            state = _make_state(player_count, vote_key, votes if votes else None)
            html = render_vote_counts_fragment(state, vote_key)

            with self.subTest(player_count=player_count):
                self.assertEqual(
                    html, '',
                    f"[random] non-empty HTML for playerCount={player_count}: "
                    f"'{html}'",
                )
                self.assertFalse(
                    _has_vote_valid_span(html),
                    f"[random] vote-valid span must not appear at "
                    f"playerCount={player_count}.",
                )
                self.assertFalse(
                    _has_vote_invalid_span(html),
                    f"[random] vote-invalid span must not appear at "
                    f"playerCount={player_count}.",
                )

    def test_random_multiple_keys_all_cards_have_spans(self):
        """
        For playerCount > 2, multiple answer keys are generated with random
        votes. Every rendered key must contain both vote-count spans.
        This simulates a full validation phase with multiple cards.
        """
        rng = random.Random(7)
        all_player_names = PLAYER_NAMES

        for sample_idx in range(200):
            player_count = rng.randint(3, 8)
            num_keys = rng.randint(2, 6)
            state = ValidationState(player_count=player_count)

            # Populate random votes for each key
            expected = {}
            for k in range(num_keys):
                key = f'player{k}|category{k}'
                num_voters = rng.randint(0, player_count)
                voters = rng.sample(all_player_names, min(num_voters, len(all_player_names)))
                votes = {name: rng.choice([True, False]) for name in voters}
                if votes:
                    state.votes[key] = votes
                v_count, i_count = _count_votes(votes)
                expected[key] = (v_count, i_count)

            for key, (exp_v, exp_i) in expected.items():
                html = render_vote_counts_fragment(state, key)
                with self.subTest(sample=sample_idx, key=key, player_count=player_count):
                    self.assertTrue(
                        _has_vote_valid_span(html),
                        f"[multi-key] vote-valid span missing for key={key!r}, "
                        f"playerCount={player_count}",
                    )
                    self.assertTrue(
                        _has_vote_invalid_span(html),
                        f"[multi-key] vote-invalid span missing for key={key!r}, "
                        f"playerCount={player_count}",
                    )
                    self.assertEqual(
                        _extract_valid_count(html), exp_v,
                        f"[multi-key] valid count wrong for key={key!r}",
                    )
                    self.assertEqual(
                        _extract_invalid_count(html), exp_i,
                        f"[multi-key] invalid count wrong for key={key!r}",
                    )


class TestVoteCountHTMLStructure(unittest.TestCase):
    """
    **Property 13: HTML Structure Validation**

    Verify the rendered HTML structure matches the expected CSS class names
    required by the front-end styling and selector logic.
    """

    def test_vote_valid_span_has_ms_2_class(self):
        """vote-valid span must also carry Bootstrap spacing class 'ms-2'."""
        state = _make_state(3, 'k', {PLAYER_NAMES[0]: True})
        html = render_vote_counts_fragment(state, 'k')

        self.assertIn(
            'ms-2',
            html,
            "vote-valid span must include 'ms-2' Bootstrap margin class.",
        )

    def test_vote_invalid_span_has_ms_1_class(self):
        """vote-invalid span must also carry Bootstrap spacing class 'ms-1'."""
        state = _make_state(3, 'k', {PLAYER_NAMES[0]: False})
        html = render_vote_counts_fragment(state, 'k')

        self.assertIn(
            'ms-1',
            html,
            "vote-invalid span must include 'ms-1' Bootstrap margin class.",
        )

    def test_vote_valid_span_contains_checkmark(self):
        """vote-valid span must contain the ✓ checkmark character."""
        state = _make_state(3, 'k')
        html = render_vote_counts_fragment(state, 'k')
        self.assertIn('✓', html, "vote-valid span must contain ✓ character.")

    def test_vote_invalid_span_contains_cross(self):
        """vote-invalid span must contain the ✗ cross character."""
        state = _make_state(3, 'k')
        html = render_vote_counts_fragment(state, 'k')
        self.assertIn('✗', html, "vote-invalid span must contain ✗ character.")

    def test_vote_valid_appears_before_vote_invalid(self):
        """vote-valid span must appear before vote-invalid span in the HTML."""
        state = _make_state(3, 'k', {PLAYER_NAMES[0]: True})
        html = render_vote_counts_fragment(state, 'k')

        valid_pos = html.find('vote-valid')
        invalid_pos = html.find('vote-invalid')

        self.assertGreater(
            valid_pos, -1, "vote-valid class must be present in HTML."
        )
        self.assertGreater(
            invalid_pos, -1, "vote-invalid class must be present in HTML."
        )
        self.assertLess(
            valid_pos, invalid_pos,
            "vote-valid span must appear before vote-invalid span in the HTML.",
        )

    def test_empty_string_for_two_players_has_no_html(self):
        """For playerCount ≤ 2, the result must be exactly empty string ''."""
        for pc in [0, 1, 2]:
            with self.subTest(player_count=pc):
                state = _make_state(pc, 'k')
                html = render_vote_counts_fragment(state, 'k')
                self.assertIsInstance(html, str)
                self.assertEqual(html, '')


if __name__ == '__main__':
    unittest.main()
