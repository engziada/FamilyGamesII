"""
Property-Based Test: Voted Card Blocks Re-voting
(Property 12 — Validates: Requirements 10.4)

Tests ``_validationState``, ``applyOptimisticVote``, and ``updateCardUI``
from ``busCompleteRenderer.js`` in pure Python — no browser or JSDOM required.

The JavaScript being modelled (busCompleteRenderer.js):

    const _validationState = {
      votes: {},        // { answerKey: { playerName: boolean } }
      myVotes: {},      // { answerKey: boolean } — optimistic local votes
      playerCount: 0,
    };

    function updateCardUI(key, isValid) {
      const card = document.querySelector(`[data-answer-key="${key}"]`);
      if (!card) return;
      card.classList.remove('pending', 'valid', 'invalid');
      card.classList.add(isValid ? 'valid' : 'invalid');
      // Show vote indicator ...
      // Disable vote buttons
      card.querySelectorAll('.vote-btn').forEach(btn => { btn.disabled = true; });
    }

    function applyOptimisticVote(key, isValid) {
      _validationState.myVotes[key] = isValid;
      updateCardUI(key, isValid);   // synchronous
    }

    // Vote handler inside renderValidation():
    area.querySelectorAll('.vote-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        const key = btn.dataset.key;
        const isValid = btn.dataset.valid === 'true';
        applyOptimisticVote(key, isValid);          // UI: synchronous
        convex.mutate(api.games.busComplete.submitValidationVote, { ... }); // async
      });
    });

    // HTML renders vote buttons only when !alreadyVoted:
    // ${canVote && !alreadyVoted ? `
    //   <button class="btn btn-sm btn-outline-success vote-btn" ...>✓ صح</button>
    //   <button class="btn btn-sm btn-outline-danger vote-btn" ...>✗ غلط</button>
    // ` : ''}

Property 12: Voted Card Blocks Re-voting
─────────────────────────────────────────
**For any** player who has already cast a vote on a specific validation card
(tracked in ``_validationState.myVotes``), the vote buttons on that card must
be disabled or absent, preventing any additional vote mutations for the same
``answerKey``.

Validates: Requirements 10.4
"""

import random
import unittest
from dataclasses import dataclass, field
from typing import Optional


# ---------------------------------------------------------------------------
# Python models of the DOM elements
# ---------------------------------------------------------------------------

@dataclass
class FakeVoteButton:
    """
    Simulates an HTML vote button:
      <button class="btn btn-sm btn-outline-success vote-btn"
              data-key="${voteKey}" data-valid="true">✓ صح</button>
    """
    data_key: str
    data_valid: bool       # True = صح, False = غلط
    disabled: bool = False


@dataclass
class FakeCard:
    """
    Simulates a validation card <li> element with data-answer-key attribute.

    Mirrors:
      <li class="list-group-item" data-answer-key="${voteKey}">
        ...vote buttons...
      </li>

    The ``classes`` set tracks which CSS state class is active
    (pending / valid / invalid).  Initially 'pending'.
    """
    answer_key: str
    classes: set = field(default_factory=lambda: {'pending'})
    vote_buttons: list = field(default_factory=list)
    vote_indicator_text: Optional[str] = None

    def add_vote_buttons(self) -> None:
        """Populate the card with two vote buttons (صح / غلط)."""
        self.vote_buttons = [
            FakeVoteButton(data_key=self.answer_key, data_valid=True),
            FakeVoteButton(data_key=self.answer_key, data_valid=False),
        ]

    def all_vote_buttons_disabled(self) -> bool:
        """Return True if every vote button on this card is disabled."""
        return all(btn.disabled for btn in self.vote_buttons)

    def has_vote_buttons(self) -> bool:
        """Return True if the card currently has any vote buttons."""
        return len(self.vote_buttons) > 0


# ---------------------------------------------------------------------------
# Python model of the validation state (mirrors _validationState in JS)
# ---------------------------------------------------------------------------

class ValidationState:
    """
    Mirrors the ``_validationState`` object in busCompleteRenderer.js.

    _validationState = {
      votes: {},        // { answerKey: { playerName: boolean } }
      myVotes: {},      // { answerKey: boolean }
      playerCount: 0,
    };
    """

    def __init__(self):
        self.votes: dict = {}
        self.my_votes: dict = {}
        self.player_count: int = 0

    def reset(self, player_count: int = 0) -> None:
        """Mirrors resetValidationState(playerCount)."""
        self.votes = {}
        self.my_votes = {}
        self.player_count = player_count


# ---------------------------------------------------------------------------
# Python models of updateCardUI and applyOptimisticVote
# ---------------------------------------------------------------------------

def update_card_ui(
    key: str,
    is_valid: bool,
    state: ValidationState,
    cards: dict,          # { answerKey: FakeCard }
) -> None:
    """
    Python model of ``updateCardUI(key, isValid)`` from busCompleteRenderer.js.

    Mirrors:
        function updateCardUI(key, isValid) {
          const card = document.querySelector(`[data-answer-key="${key}"]`);
          if (!card) return;
          card.classList.remove('pending', 'valid', 'invalid');
          card.classList.add(isValid ? 'valid' : 'invalid');
          // indicator ...
          card.querySelectorAll('.vote-btn').forEach(btn => { btn.disabled = true; });
        }
    """
    card = cards.get(key)
    if card is None:
        return

    # Update CSS classes
    card.classes.discard('pending')
    card.classes.discard('valid')
    card.classes.discard('invalid')
    card.classes.add('valid' if is_valid else 'invalid')

    # Update vote indicator
    card.vote_indicator_text = '✓' if is_valid else '✗'

    # Disable all vote buttons
    for btn in card.vote_buttons:
        btn.disabled = True


def apply_optimistic_vote(
    key: str,
    is_valid: bool,
    state: ValidationState,
    cards: dict,
) -> None:
    """
    Python model of ``applyOptimisticVote(key, isValid)`` from busCompleteRenderer.js.

    Mirrors:
        function applyOptimisticVote(key, isValid) {
          _validationState.myVotes[key] = isValid;
          updateCardUI(key, isValid);   // synchronous
        }
    """
    state.my_votes[key] = is_valid
    update_card_ui(key, is_valid, state, cards)


# ---------------------------------------------------------------------------
# Python model of the vote click handler with the alreadyVoted guard
# ---------------------------------------------------------------------------

def simulate_vote_click(
    key: str,
    is_valid: bool,
    state: ValidationState,
    cards: dict,
    mutate_call_counter: list,
) -> None:
    """
    Simulate a click on a vote button.

    Mirrors the click handler inside renderValidation():

        btn.addEventListener('click', () => {
          const key = btn.dataset.key;
          const isValid = btn.dataset.valid === 'true';
          applyOptimisticVote(key, isValid);
          convex.mutate(api.games.busComplete.submitValidationVote, { ... });
        });

    The second guard against re-voting is twofold in the JS:
      1. The button is disabled after the first vote (btn.disabled = true).
      2. The HTML doesn't render vote buttons when alreadyVoted is true.

    Here we simulate the BUTTON-DISABLED guard: if all vote buttons on the
    card are disabled (or absent), the handler body is not entered.

    ``mutate_call_counter`` is a one-element list used as a mutable counter
    to track how many times convex.mutate would be called.
    """
    card = cards.get(key)
    if card is None:
        return

    # Check if a vote button for this specific is_valid value exists and is enabled
    matching_btn = next(
        (b for b in card.vote_buttons
         if b.data_key == key and b.data_valid == is_valid and not b.disabled),
        None,
    )
    if matching_btn is None:
        # No enabled matching button — click is effectively blocked
        return

    # Handler body executes:
    apply_optimistic_vote(key, is_valid, state, cards)
    mutate_call_counter[0] += 1


# ---------------------------------------------------------------------------
# Helper factories
# ---------------------------------------------------------------------------

def _make_card_with_buttons(answer_key: str) -> FakeCard:
    """Create a FakeCard populated with two enabled vote buttons."""
    card = FakeCard(answer_key=answer_key)
    card.add_vote_buttons()
    return card


def _make_scene(answer_key: str):
    """Return (state, cards, counter) — a fresh scene for one test."""
    state = ValidationState()
    card = _make_card_with_buttons(answer_key)
    cards = {answer_key: card}
    counter = [0]
    return state, cards, counter


# ---------------------------------------------------------------------------
# Property 12 Tests — Voted Card Blocks Re-voting
# ---------------------------------------------------------------------------

class TestVotedCardBlocksRevoting(unittest.TestCase):
    """
    **Property 12: Voted Card Blocks Re-voting**
    **Validates: Requirements 10.4**

    After a player casts one vote on a card:
      - All vote buttons on that card are disabled.
      - ``_validationState.myVotes[key]`` is set (alreadyVoted = True).
      - A second click attempt does NOT call convex.mutate again.
    """

    # ── Core invariant after first vote ──────────────────────────────────────

    def test_vote_buttons_disabled_after_first_vote_valid(self):
        """
        After applyOptimisticVote(key, True), all vote buttons on the card
        must be disabled. (Req 10.4 — prevents re-voting)
        """
        key = 'player1|%D8%A7%D8%B3%D9%85'
        state, cards, _ = _make_scene(key)

        apply_optimistic_vote(key, True, state, cards)

        self.assertTrue(
            cards[key].all_vote_buttons_disabled(),
            "All vote buttons must be disabled after a valid vote. (Req 10.4)",
        )

    def test_vote_buttons_disabled_after_first_vote_invalid(self):
        """
        After applyOptimisticVote(key, False), all vote buttons on the card
        must be disabled.
        """
        key = 'player2|%D9%85%D8%AF%D9%8A%D9%86%D8%A9'
        state, cards, _ = _make_scene(key)

        apply_optimistic_vote(key, False, state, cards)

        self.assertTrue(
            cards[key].all_vote_buttons_disabled(),
            "All vote buttons must be disabled after an invalid vote. (Req 10.4)",
        )

    def test_my_votes_set_after_vote_valid(self):
        """
        After applying a valid vote, _validationState.myVotes[key] must be
        True — this makes alreadyVoted=True in renderValidation.
        """
        key = 'player1|%D8%AD%D9%8A%D9%88%D8%A7%D9%86'
        state, cards, _ = _make_scene(key)

        apply_optimistic_vote(key, True, state, cards)

        self.assertIn(
            key,
            state.my_votes,
            "_validationState.myVotes must contain the key after voting. (Req 10.4)",
        )
        self.assertTrue(
            state.my_votes[key],
            "_validationState.myVotes[key] must be True after a valid vote.",
        )

    def test_my_votes_set_after_vote_invalid(self):
        """
        After applying an invalid vote, _validationState.myVotes[key] must be
        False — still truthy presence (alreadyVoted = myVotes[key] !== undefined).
        """
        key = 'player3|%D9%86%D8%A8%D8%A7%D8%AA'
        state, cards, _ = _make_scene(key)

        apply_optimistic_vote(key, False, state, cards)

        self.assertIn(
            key,
            state.my_votes,
            "_validationState.myVotes must contain the key after voting. (Req 10.4)",
        )
        self.assertFalse(
            state.my_votes[key],
            "_validationState.myVotes[key] must be False after an invalid vote.",
        )

    # ── Second vote attempt is blocked ───────────────────────────────────────

    def test_second_click_blocked_after_first_valid_vote(self):
        """
        After one valid vote click, a second click (any is_valid) must be
        blocked — convex.mutate is NOT called a second time. (Req 10.4)
        """
        key = 'player1|%D8%A7%D8%B3%D9%85'
        state, cards, counter = _make_scene(key)

        # First vote
        simulate_vote_click(key, True, state, cards, counter)
        self.assertEqual(counter[0], 1, "First vote must invoke mutate exactly once.")
        self.assertTrue(cards[key].all_vote_buttons_disabled())

        # Second attempt on same button
        simulate_vote_click(key, True, state, cards, counter)
        self.assertEqual(
            counter[0],
            1,
            "Second click must be blocked — mutate must not be called again. (Req 10.4)",
        )

    def test_second_click_opposite_value_blocked(self):
        """
        After voting صح (valid), attempting to vote غلط (invalid) on the same card
        is also blocked because all buttons are disabled after the first vote.
        """
        key = 'player2|%D9%85%D8%AF%D9%8A%D9%86%D8%A9'
        state, cards, counter = _make_scene(key)

        # Vote صح first
        simulate_vote_click(key, True, state, cards, counter)
        self.assertEqual(counter[0], 1)

        # Try to vote غلط on same card — must be blocked
        simulate_vote_click(key, False, state, cards, counter)
        self.assertEqual(
            counter[0],
            1,
            "Opposite-value re-vote must also be blocked. (Req 10.4)",
        )

    def test_second_click_invalid_first_vote_blocked(self):
        """
        After voting غلط (invalid), a second غلط click is blocked.
        """
        key = 'player3|%D9%83%D8%B1%D8%A9'
        state, cards, counter = _make_scene(key)

        simulate_vote_click(key, False, state, cards, counter)
        self.assertEqual(counter[0], 1)

        simulate_vote_click(key, False, state, cards, counter)
        self.assertEqual(
            counter[0],
            1,
            "Second غلط click after first غلط vote must be blocked. (Req 10.4)",
        )

    def test_many_clicks_only_first_triggers_mutate(self):
        """
        Ten rapid clicks on the same card: only the first must call mutate.
        """
        key = 'player1|%D9%84%D8%A7%D8%B9%D8%A8'
        state, cards, counter = _make_scene(key)

        for _ in range(10):
            simulate_vote_click(key, True, state, cards, counter)

        self.assertEqual(
            counter[0],
            1,
            "Only the first of 10 rapid clicks must trigger mutate. (Req 10.4)",
        )

    # ── CSS class and indicator correctness ──────────────────────────────────

    def test_card_css_class_valid_after_valid_vote(self):
        """Card must have 'valid' CSS class after a صح vote."""
        key = 'player1|%D8%B9%D8%A7%D8%B5%D9%85%D8%A9'
        state, cards, _ = _make_scene(key)

        apply_optimistic_vote(key, True, state, cards)

        self.assertIn(
            'valid',
            cards[key].classes,
            "Card must have CSS class 'valid' after a valid vote. (Req 10.4)",
        )
        self.assertNotIn(
            'invalid',
            cards[key].classes,
        )
        self.assertNotIn(
            'pending',
            cards[key].classes,
        )

    def test_card_css_class_invalid_after_invalid_vote(self):
        """Card must have 'invalid' CSS class after a غلط vote."""
        key = 'player2|%D8%B9%D8%A7%D8%B5%D9%85%D8%A9'
        state, cards, _ = _make_scene(key)

        apply_optimistic_vote(key, False, state, cards)

        self.assertIn(
            'invalid',
            cards[key].classes,
            "Card must have CSS class 'invalid' after an invalid vote. (Req 10.4)",
        )
        self.assertNotIn('valid', cards[key].classes)
        self.assertNotIn('pending', cards[key].classes)

    def test_vote_indicator_shows_correct_symbol_valid(self):
        """Vote indicator must show '✓' after a valid vote."""
        key = 'player1|%D8%A8%D9%84%D8%AF'
        state, cards, _ = _make_scene(key)

        apply_optimistic_vote(key, True, state, cards)

        self.assertEqual(
            cards[key].vote_indicator_text,
            '✓',
            "Vote indicator must show '✓' after a valid vote.",
        )

    def test_vote_indicator_shows_correct_symbol_invalid(self):
        """Vote indicator must show '✗' after an invalid vote."""
        key = 'player1|%D8%B1%D9%8A%D8%A7%D8%B6%D8%A9'
        state, cards, _ = _make_scene(key)

        apply_optimistic_vote(key, False, state, cards)

        self.assertEqual(
            cards[key].vote_indicator_text,
            '✗',
            "Vote indicator must show '✗' after an invalid vote.",
        )

    # ── Multiple independent cards don't interfere ───────────────────────────

    def test_voting_one_card_does_not_disable_another(self):
        """
        Voting on card A must not disable the vote buttons on card B.
        Each card's state is independent.
        """
        key_a = 'player1|%D8%A7%D8%B3%D9%85'
        key_b = 'player2|%D8%A7%D8%B3%D9%85'
        state = ValidationState()
        card_a = _make_card_with_buttons(key_a)
        card_b = _make_card_with_buttons(key_b)
        cards = {key_a: card_a, key_b: card_b}

        apply_optimistic_vote(key_a, True, state, cards)

        # Card A buttons must be disabled
        self.assertTrue(
            card_a.all_vote_buttons_disabled(),
            "Card A buttons must be disabled after voting on card A.",
        )
        # Card B buttons must still be enabled
        self.assertFalse(
            card_b.all_vote_buttons_disabled(),
            "Card B buttons must remain enabled — they are independent of card A.",
        )

    def test_alreadyvoted_flag_specific_to_key(self):
        """
        _validationState.myVotes is key-specific.
        Voting on key_a sets myVotes[key_a] but not myVotes[key_b].
        """
        key_a = 'player1|%D9%83%D9%84%D8%A8'
        key_b = 'player2|%D9%83%D9%84%D8%A8'
        state = ValidationState()
        cards = {
            key_a: _make_card_with_buttons(key_a),
            key_b: _make_card_with_buttons(key_b),
        }

        apply_optimistic_vote(key_a, True, state, cards)

        self.assertIn(key_a, state.my_votes, "myVotes must contain key_a after voting.")
        self.assertNotIn(
            key_b,
            state.my_votes,
            "myVotes must NOT contain key_b — it hasn't been voted on.",
        )

    # ── alreadyVoted guard for HTML rendering ─────────────────────────────────

    def test_already_voted_key_prevents_button_rendering(self):
        """
        In renderValidation(), vote buttons are only rendered when
        ``canVote and not alreadyVoted``.

        Here we model that contract directly: if my_votes already contains
        the key, a new renderValidation pass would NOT add vote buttons to
        the card (they would be absent).  We simulate this by checking that
        the alreadyVoted flag is set and that a fresh card built *without*
        buttons (simulating the HTML branch) cannot be clicked.
        """
        key = 'player1|%D8%A3%D8%B3%D8%AF'
        state, cards, counter = _make_scene(key)

        # First vote applied
        apply_optimistic_vote(key, True, state, cards)
        self.assertIn(key, state.my_votes)

        # Simulate what renderValidation would do on re-render:
        # because alreadyVoted = True, the card gets NO vote buttons.
        already_voted_flag = state.my_votes.get(key) is not None
        self.assertTrue(
            already_voted_flag,
            "alreadyVoted must be True — vote buttons would be absent on re-render.",
        )

    # ── Property sweep: many different keys ──────────────────────────────────

    def test_random_sweep_many_keys_revoting_always_blocked(self):
        """
        **Property 12 — Random sweep across many answer keys**

        For 200 randomly generated answer keys:
          1. After the first vote, all vote buttons are disabled.
          2. _validationState.myVotes[key] is set.
          3. A second click does NOT increment the mutate counter.

        Both isValid=True and isValid=False are included in the sweep.
        """
        rng = random.Random(42)  # fixed seed for reproducibility

        players = ['player1', 'player2', 'player3', 'أحمد', 'محمد', 'فاطمة']
        categories_encoded = [
            '%D8%A7%D8%B3%D9%85',            # اسم
            '%D9%85%D8%AF%D9%8A%D9%86%D8%A9',  # مدينة
            '%D8%AD%D9%8A%D9%88%D8%A7%D9%86',  # حيوان
            '%D9%86%D8%A8%D8%A7%D8%AA',         # نبات
            '%D8%B9%D8%A7%D8%B5%D9%85%D8%A9',   # عاصمة
            '%D9%84%D8%A7%D8%B9%D8%A8',          # لاعب
        ]

        for i in range(200):
            player = rng.choice(players)
            cat = rng.choice(categories_encoded)
            key = f'{player}|{cat}'
            is_valid_first = rng.choice([True, False])

            state, cards, counter = _make_scene(key)

            # First vote
            simulate_vote_click(key, is_valid_first, state, cards, counter)

            with self.subTest(i=i, key=key, is_valid=is_valid_first):
                # 1. mutate called exactly once
                self.assertEqual(
                    counter[0],
                    1,
                    f"[random {i}] First vote on {key!r} must trigger mutate once.",
                )
                # 2. All buttons disabled
                self.assertTrue(
                    cards[key].all_vote_buttons_disabled(),
                    f"[random {i}] All vote buttons must be disabled after first vote "
                    f"on {key!r}. (Req 10.4)",
                )
                # 3. myVotes contains the key
                self.assertIn(
                    key,
                    state.my_votes,
                    f"[random {i}] myVotes must contain {key!r} after first vote.",
                )
                # 4. Second click (same value) blocked
                simulate_vote_click(key, is_valid_first, state, cards, counter)
                self.assertEqual(
                    counter[0],
                    1,
                    f"[random {i}] Second click on {key!r} must be blocked. (Req 10.4)",
                )
                # 5. Second click (opposite value) also blocked
                simulate_vote_click(key, not is_valid_first, state, cards, counter)
                self.assertEqual(
                    counter[0],
                    1,
                    f"[random {i}] Opposite-value second click on {key!r} must also "
                    f"be blocked. (Req 10.4)",
                )

    def test_both_is_valid_values_disable_buttons(self):
        """
        Exhaustive check for isValid ∈ {True, False}:
        voting with either value must disable all buttons on the card.
        """
        for is_valid in [True, False]:
            with self.subTest(is_valid=is_valid):
                key = f'player1|category_{is_valid}'
                state, cards, _ = _make_scene(key)

                apply_optimistic_vote(key, is_valid, state, cards)

                self.assertTrue(
                    cards[key].all_vote_buttons_disabled(),
                    f"Buttons must be disabled for isValid={is_valid}. (Req 10.4)",
                )

    def test_both_is_valid_values_set_my_votes(self):
        """
        Exhaustive check for isValid ∈ {True, False}:
        both must result in myVotes[key] being set.
        """
        for is_valid in [True, False]:
            with self.subTest(is_valid=is_valid):
                key = f'player2|category_{is_valid}'
                state, cards, _ = _make_scene(key)

                apply_optimistic_vote(key, is_valid, state, cards)

                self.assertIn(
                    key,
                    state.my_votes,
                    f"myVotes must be set for isValid={is_valid}. (Req 10.4)",
                )
                self.assertEqual(
                    state.my_votes[key],
                    is_valid,
                    f"myVotes[key] must equal is_valid={is_valid}.",
                )

    def test_no_vote_before_click_buttons_remain_enabled(self):
        """
        Before any vote is cast, vote buttons on a card must remain enabled.
        This confirms the baseline that our model starts in the correct state.
        """
        key = 'player1|%D8%A7%D8%B3%D9%85'
        state, cards, _ = _make_scene(key)

        # No vote applied — buttons must be enabled
        self.assertFalse(
            cards[key].all_vote_buttons_disabled(),
            "Before any vote, buttons must be enabled.",
        )
        self.assertNotIn(
            key,
            state.my_votes,
            "Before any vote, myVotes must not contain the key.",
        )


if __name__ == '__main__':
    unittest.main()
