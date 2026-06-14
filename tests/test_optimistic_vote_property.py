"""
Property-Based Test: Optimistic Vote Immediate CSS Update
(Property 11 — Validates: Requirements 10.2)

Tests the ``applyOptimisticVote(key, isValid)`` and ``updateCardUI(key, isValid)``
functions from ``busCompleteRenderer.js`` in pure Python — no browser or JSDOM
required.

The JavaScript functions being modelled:

    function updateCardUI(key, isValid) {
      const card = document.querySelector(`[data-answer-key="${key}"]`);
      if (!card) return;

      card.classList.remove('pending', 'valid', 'invalid');
      card.classList.add(isValid ? 'valid' : 'invalid');

      // Show vote indicator
      let indicator = card.querySelector('.user-vote-indicator');
      if (!indicator) {
        indicator = document.createElement('div');
        indicator.className = 'user-vote-indicator';
        card.prepend(indicator);
      }
      indicator.className = `user-vote-indicator ${isValid ? 'valid' : 'invalid'}`;
      indicator.textContent = isValid ? '✓' : '✗';

      // Disable vote buttons
      card.querySelectorAll('.vote-btn').forEach(btn => { btn.disabled = true; });
    }

    function applyOptimisticVote(key, isValid) {
      _validationState.myVotes[key] = isValid;
      // Update only the affected card's CSS class — no full re-render (synchronous)
      updateCardUI(key, isValid);
    }

The click handler that uses these functions:

    btn.addEventListener('click', () => {
      const key = btn.dataset.key;
      const isValid = btn.dataset.valid === 'true';

      // 1. Apply optimistic update immediately (synchronous)
      applyOptimisticVote(key, isValid);

      // 2. Send to server (async — no await needed for UI update)
      convex.mutate(...);
    });

Property 11: Optimistic Vote Immediate CSS Update
───────────────────────────────────────────────────
**For any** vote action (valid or invalid) on any validation card, the
card's CSS class must be updated synchronously — before the Convex mutation
promise resolves.

Specifically, after calling ``applyOptimisticVote(key, isValid)``:
  - ``_validationState.myVotes[key] === isValid``
  - The card no longer has class 'pending'
  - The card has class 'valid' (when isValid=True) or 'invalid' (when isValid=False)
  - The card does NOT have the opposite class ('invalid' when valid, 'valid' when invalid)
  - The CSS update happens BEFORE any async operation (modelled by checking state
    before the async mock is called/resolved)

Validates: Requirements 10.2
"""

import random
import string
import unittest
from dataclasses import dataclass, field
from typing import Optional

# ---------------------------------------------------------------------------
# Python model of a fake classList (mirrors DOM DOMTokenList behaviour)
# ---------------------------------------------------------------------------

class FakeClassList:
    """
    Simulates ``HTMLElement.classList`` with ``add``, ``remove``, and
    ``contains`` methods — mirroring the JS DOMTokenList API used by
    ``updateCardUI()``.
    """

    def __init__(self, *initial_classes: str):
        self._classes: set = set(initial_classes)

    def add(self, *classes: str) -> None:
        """Add one or more CSS class names."""
        for cls in classes:
            self._classes.add(cls)

    def remove(self, *classes: str) -> None:
        """Remove one or more CSS class names (no-op if not present)."""
        for cls in classes:
            self._classes.discard(cls)

    def contains(self, cls: str) -> bool:
        """Return True if the class is present."""
        return cls in self._classes

    def __repr__(self) -> str:
        return f"FakeClassList({sorted(self._classes)!r})"


# ---------------------------------------------------------------------------
# Python model of a fake vote button
# ---------------------------------------------------------------------------

@dataclass
class FakeVoteButton:
    """
    Simulates a ``<button class="vote-btn">`` element.
    Tracks whether it has been disabled by ``updateCardUI()``.
    """
    data_key: str = ''
    data_valid: str = 'true'  # 'true' or 'false' — mirrors dataset.valid
    disabled: bool = False


# ---------------------------------------------------------------------------
# Python model of a fake validation card element
# ---------------------------------------------------------------------------

@dataclass
class FakeCard:
    """
    Simulates a ``<li data-answer-key="...">`` element — the validation
    card that ``updateCardUI()`` targets via
    ``document.querySelector('[data-answer-key="..."]')``.

    Starts with class 'pending' (the initial state before any vote).
    """
    answer_key: str = ''
    class_list: FakeClassList = field(default_factory=lambda: FakeClassList('pending'))
    vote_buttons: list = field(default_factory=list)

    # Tracks whether a .user-vote-indicator div has been prepended
    vote_indicator_class: Optional[str] = None
    vote_indicator_text: Optional[str] = None

    # Tracks whether convex.mutate was called (for the synchronicity check)
    async_mutation_called: bool = False


# ---------------------------------------------------------------------------
# Python model of _validationState
# ---------------------------------------------------------------------------

@dataclass
class ValidationState:
    """
    Python model of the ``_validationState`` singleton inside
    ``busCompleteRenderer.js``.

    ``my_votes`` mirrors ``_validationState.myVotes``.
    """
    my_votes: dict = field(default_factory=dict)   # { key: bool }
    votes: dict = field(default_factory=dict)       # server-side vote counts
    player_count: int = 0


# ---------------------------------------------------------------------------
# Fake DOM registry (maps answer_key → FakeCard)
# ---------------------------------------------------------------------------

class FakeDom:
    """
    Simulates ``document.querySelector('[data-answer-key="..."]')``
    by maintaining a registry of FakeCard objects keyed by answer_key.
    """

    def __init__(self):
        self._cards: dict = {}   # { answer_key: FakeCard }

    def add_card(self, card: FakeCard) -> None:
        self._cards[card.answer_key] = card

    def query_by_answer_key(self, key: str) -> Optional[FakeCard]:
        """Return the card with the given answer_key, or None."""
        return self._cards.get(key)


# ---------------------------------------------------------------------------
# Python model of updateCardUI
# ---------------------------------------------------------------------------

def update_card_ui(
    dom: FakeDom,
    key: str,
    is_valid: bool,
) -> None:
    """
    Python model of ``updateCardUI(key, isValid)`` from
    ``busCompleteRenderer.js``.

    Mirrors exactly:

        const card = document.querySelector(`[data-answer-key="${key}"]`);
        if (!card) return;

        card.classList.remove('pending', 'valid', 'invalid');
        card.classList.add(isValid ? 'valid' : 'invalid');

        let indicator = card.querySelector('.user-vote-indicator');
        if (!indicator) {
          indicator = document.createElement('div');
          indicator.className = 'user-vote-indicator';
          card.prepend(indicator);
        }
        indicator.className = `user-vote-indicator ${isValid ? 'valid' : 'invalid'}`;
        indicator.textContent = isValid ? '✓' : '✗';

        card.querySelectorAll('.vote-btn').forEach(btn => { btn.disabled = true; });
    """
    card = dom.query_by_answer_key(key)
    if card is None:
        return

    # Remove all three state classes, then add the correct one
    card.class_list.remove('pending', 'valid', 'invalid')
    card.class_list.add('valid' if is_valid else 'invalid')

    # Update vote indicator
    card.vote_indicator_class = f'user-vote-indicator {"valid" if is_valid else "invalid"}'
    card.vote_indicator_text = '✓' if is_valid else '✗'

    # Disable all vote buttons on the card
    for btn in card.vote_buttons:
        btn.disabled = True


# ---------------------------------------------------------------------------
# Python model of applyOptimisticVote
# ---------------------------------------------------------------------------

def apply_optimistic_vote(
    dom: FakeDom,
    state: ValidationState,
    key: str,
    is_valid: bool,
) -> None:
    """
    Python model of ``applyOptimisticVote(key, isValid)`` from
    ``busCompleteRenderer.js``.

    Mirrors exactly:

        function applyOptimisticVote(key, isValid) {
          _validationState.myVotes[key] = isValid;
          updateCardUI(key, isValid);     ← synchronous, no await
        }

    The critical property: the state update and CSS update both happen
    synchronously here — BEFORE any async operation (convex.mutate).
    """
    # 1. Update optimistic state (synchronous)
    state.my_votes[key] = is_valid

    # 2. Update card UI (synchronous — no await)
    update_card_ui(dom, key, is_valid)


# ---------------------------------------------------------------------------
# Python model of the vote button click handler
# ---------------------------------------------------------------------------

def simulate_vote_button_click(
    dom: FakeDom,
    state: ValidationState,
    btn: FakeVoteButton,
    async_mutation_fn=None,
) -> None:
    """
    Simulate a click on a ``.vote-btn`` element.

    Mirrors the JS handler in ``renderValidation()``:

        btn.addEventListener('click', () => {
          const key = btn.dataset.key;
          const isValid = btn.dataset.valid === 'true';

          // 1. Apply optimistic update immediately (synchronous)
          applyOptimisticVote(key, isValid);

          // 2. Send to server (async — no await needed for UI update)
          convex.mutate(...);
        });

    The ``async_mutation_fn`` is a callable that records whether it was
    called.  By checking the card's CSS state BEFORE calling it (which
    is what the synchronous execution model guarantees), we verify that
    the CSS update precedes the async step.
    """
    key = btn.data_key
    is_valid = btn.data_valid == 'true'

    # 1. Synchronous optimistic update — CSS must be updated HERE, before step 2
    apply_optimistic_vote(dom, state, key, is_valid)

    # Snapshot the card state immediately after the synchronous update,
    # before the async mutation is called (this models the event-loop order).
    card = dom.query_by_answer_key(key)
    snapshot_classes_after_sync = (
        frozenset(['valid', 'invalid', 'pending']) & card.class_list._classes
        if card else frozenset()
    )
    snapshot_my_votes_after_sync = dict(state.my_votes)

    # 2. Async mutation (fires after synchronous step — not awaited)
    if async_mutation_fn is not None:
        async_mutation_fn(key, is_valid)
        if card:
            card.async_mutation_called = True

    # Return snapshots so tests can assert on the state BEFORE the async step
    return snapshot_classes_after_sync, snapshot_my_votes_after_sync


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_card(key: str, initial_classes=('pending',), button_count: int = 2) -> FakeCard:
    """
    Create a FakeCard with the given answer key, initial CSS classes,
    and the specified number of FakeVoteButtons.
    """
    cl = FakeClassList(*initial_classes)
    buttons = [
        FakeVoteButton(data_key=key, data_valid='true'),
        FakeVoteButton(data_key=key, data_valid='false'),
    ][:button_count]
    return FakeCard(answer_key=key, class_list=cl, vote_buttons=buttons)


def _setup(key: str, is_valid: bool):
    """
    Quick setup helper: creates a FakeDom, a FakeCard, and a ValidationState.
    Returns (dom, state, card, async_call_tracker).
    """
    dom = FakeDom()
    state = ValidationState()
    card = _make_card(key)
    dom.add_card(card)
    async_calls = []

    def fake_async_mutation(k, v):
        async_calls.append((k, v))

    return dom, state, card, fake_async_mutation, async_calls


# ---------------------------------------------------------------------------
# Property 11 Tests — Optimistic Vote Immediate CSS Update
# ---------------------------------------------------------------------------

class TestApplyOptimisticVoteStateUpdate(unittest.TestCase):
    """
    **Property 11 (part 1): _validationState.myVotes is updated synchronously.**
    **Validates: Requirements 10.2**

    After calling ``applyOptimisticVote(key, isValid)``,
    ``_validationState.myVotes[key]`` must equal ``isValid``.
    """

    def test_my_votes_set_for_valid_vote(self):
        """myVotes[key] === True after applyOptimisticVote(key, True)."""
        dom, state, card, mutation_fn, _ = _setup('alice|cat1', True)
        apply_optimistic_vote(dom, state, 'alice|cat1', True)
        self.assertIn(
            'alice|cat1',
            state.my_votes,
            "myVotes must contain the key after applyOptimisticVote().",
        )
        self.assertTrue(
            state.my_votes['alice|cat1'],
            "myVotes['alice|cat1'] must be True after a valid vote.",
        )

    def test_my_votes_set_for_invalid_vote(self):
        """myVotes[key] === False after applyOptimisticVote(key, False)."""
        dom, state, card, _, _ = _setup('bob|cat2', False)
        apply_optimistic_vote(dom, state, 'bob|cat2', False)
        self.assertIn('bob|cat2', state.my_votes)
        self.assertFalse(
            state.my_votes['bob|cat2'],
            "myVotes['bob|cat2'] must be False after an invalid vote.",
        )

    def test_my_votes_value_matches_is_valid(self):
        """myVotes[key] must equal is_valid for both True and False."""
        for is_valid in (True, False):
            with self.subTest(is_valid=is_valid):
                dom, state, card, _, _ = _setup('player1|food', is_valid)
                apply_optimistic_vote(dom, state, 'player1|food', is_valid)
                self.assertEqual(
                    state.my_votes['player1|food'],
                    is_valid,
                    f"myVotes must equal is_valid={is_valid} after optimistic vote.",
                )

    def test_my_votes_updated_before_any_async(self):
        """
        myVotes must be updated synchronously BEFORE the async mutation fires.
        Model: check myVotes immediately after applyOptimisticVote, before
        calling the async mock.
        """
        dom, state, card, mutation_fn, async_calls = _setup('alice|animals', True)

        # Verify no mutation has been called yet
        self.assertEqual(len(async_calls), 0)

        # Apply optimistic vote (synchronous)
        apply_optimistic_vote(dom, state, 'alice|animals', True)

        # Immediately check state — BEFORE calling async mutation
        self.assertTrue(
            state.my_votes.get('alice|animals'),
            "myVotes must be updated synchronously — before any async operation.",
        )

        # Now call the async mutation (representing step 2 in the click handler)
        mutation_fn('alice|animals', True)
        self.assertEqual(len(async_calls), 1,
                         "Async mutation should have been called once (step 2).")

        # State was already updated before async — unchanged by async call
        self.assertTrue(state.my_votes['alice|animals'])


class TestUpdateCardUICSSClasses(unittest.TestCase):
    """
    **Property 11 (part 2): Card CSS class is updated synchronously.**
    **Validates: Requirements 10.2**

    After calling ``applyOptimisticVote(key, isValid)`` (which calls ``updateCardUI``):
      - The card no longer has class 'pending'
      - The card has class 'valid' when isValid=True
      - The card has class 'invalid' when isValid=False
      - The card does NOT have the opposite class
    """

    def test_pending_class_removed_after_valid_vote(self):
        """'pending' class must be removed after a valid vote."""
        dom, state, card, _, _ = _setup('a|b', True)
        self.assertTrue(card.class_list.contains('pending'), "Card starts with 'pending'.")
        apply_optimistic_vote(dom, state, 'a|b', True)
        self.assertFalse(
            card.class_list.contains('pending'),
            "Card must no longer have 'pending' class after valid vote.",
        )

    def test_pending_class_removed_after_invalid_vote(self):
        """'pending' class must be removed after an invalid vote."""
        dom, state, card, _, _ = _setup('a|c', False)
        self.assertTrue(card.class_list.contains('pending'), "Card starts with 'pending'.")
        apply_optimistic_vote(dom, state, 'a|c', False)
        self.assertFalse(
            card.class_list.contains('pending'),
            "Card must no longer have 'pending' class after invalid vote.",
        )

    def test_valid_class_added_for_valid_vote(self):
        """'valid' class must be added after a valid vote."""
        dom, state, card, _, _ = _setup('x|y', True)
        apply_optimistic_vote(dom, state, 'x|y', True)
        self.assertTrue(
            card.class_list.contains('valid'),
            "Card must have 'valid' class after a valid vote (isValid=True).",
        )

    def test_invalid_class_added_for_invalid_vote(self):
        """'invalid' class must be added after an invalid vote."""
        dom, state, card, _, _ = _setup('x|z', False)
        apply_optimistic_vote(dom, state, 'x|z', False)
        self.assertTrue(
            card.class_list.contains('invalid'),
            "Card must have 'invalid' class after an invalid vote (isValid=False).",
        )

    def test_no_opposite_class_after_valid_vote(self):
        """After a valid vote, card must NOT have 'invalid' class."""
        dom, state, card, _, _ = _setup('p|q', True)
        apply_optimistic_vote(dom, state, 'p|q', True)
        self.assertFalse(
            card.class_list.contains('invalid'),
            "Card must NOT have 'invalid' class after a valid vote.",
        )

    def test_no_opposite_class_after_invalid_vote(self):
        """After an invalid vote, card must NOT have 'valid' class."""
        dom, state, card, _, _ = _setup('p|r', False)
        apply_optimistic_vote(dom, state, 'p|r', False)
        self.assertFalse(
            card.class_list.contains('valid'),
            "Card must NOT have 'valid' class after an invalid vote.",
        )

    def test_only_one_state_class_after_vote(self):
        """
        After a vote, the card must have exactly one of {valid, invalid}
        and must not have 'pending'.
        """
        for is_valid in (True, False):
            with self.subTest(is_valid=is_valid):
                dom, state, card, _, _ = _setup('k|l', is_valid)
                apply_optimistic_vote(dom, state, 'k|l', is_valid)

                state_classes = {'valid', 'invalid', 'pending'}
                present = {c for c in state_classes if card.class_list.contains(c)}
                expected = {'valid' if is_valid else 'invalid'}

                self.assertEqual(
                    present,
                    expected,
                    f"After vote (isValid={is_valid}), card state classes should be "
                    f"{expected!r}, but got {present!r}.",
                )

    def test_css_update_before_async_mutation(self):
        """
        Critical synchronicity test: the CSS class must be updated BEFORE the
        async mutation is called.

        This models the JS execution order in the click handler:
          1. applyOptimisticVote(key, isValid)  ← synchronous CSS update
          2. convex.mutate(...)                  ← async, not awaited

        We verify that after step 1 (before step 2), the CSS is already updated.
        """
        dom, state, card, mutation_fn, async_calls = _setup('alice|sports', True)

        # Capture the card's CSS state before any async call
        snapshot_before_async, snapshot_votes = simulate_vote_button_click(
            dom, state,
            FakeVoteButton(data_key='alice|sports', data_valid='true'),
            async_mutation_fn=mutation_fn,
        )

        # The snapshot was taken AFTER the synchronous step, BEFORE the async step.
        # Verify the CSS was already correct at that point.
        self.assertIn(
            'valid',
            snapshot_before_async,
            "CSS class 'valid' must be in the snapshot taken BEFORE async mutation "
            "(synchronous update must precede async call).",
        )
        self.assertNotIn(
            'pending',
            snapshot_before_async,
            "CSS class 'pending' must be GONE in the snapshot taken BEFORE async "
            "mutation (synchronous update must precede async call).",
        )
        self.assertNotIn(
            'invalid',
            snapshot_before_async,
            "CSS class 'invalid' must NOT be in snapshot when vote is valid.",
        )

        # Also verify the async mutation was called (step 2 did fire)
        self.assertEqual(len(async_calls), 1, "Async mutation must be called (step 2).")

    def test_css_update_before_async_mutation_invalid_vote(self):
        """
        Same as above but for an invalid vote.
        """
        dom, state, card, mutation_fn, async_calls = _setup('bob|colors', False)

        snapshot_before_async, _ = simulate_vote_button_click(
            dom, state,
            FakeVoteButton(data_key='bob|colors', data_valid='false'),
            async_mutation_fn=mutation_fn,
        )

        self.assertIn(
            'invalid',
            snapshot_before_async,
            "CSS class 'invalid' must be in the pre-async snapshot for invalid vote.",
        )
        self.assertNotIn(
            'pending',
            snapshot_before_async,
            "CSS class 'pending' must be gone before async mutation fires.",
        )
        self.assertNotIn(
            'valid',
            snapshot_before_async,
            "CSS class 'valid' must NOT be present for an invalid vote.",
        )


class TestUpdateCardUIVoteButtons(unittest.TestCase):
    """
    **Property 11 (part 3): Vote buttons are disabled after optimistic update.**
    **Validates: Requirements 10.2**

    After ``applyOptimisticVote(key, isValid)``, all ``.vote-btn`` elements on
    the card must be disabled — preventing further votes on the same card.
    """

    def test_vote_buttons_disabled_after_valid_vote(self):
        """All vote buttons must be disabled after a valid vote."""
        dom, state, card, _, _ = _setup('p1|cat', True)
        # Both buttons start enabled
        for btn in card.vote_buttons:
            self.assertFalse(btn.disabled, "Buttons should start enabled.")

        apply_optimistic_vote(dom, state, 'p1|cat', True)

        for i, btn in enumerate(card.vote_buttons):
            self.assertTrue(
                btn.disabled,
                f"Vote button {i} must be disabled after valid vote.",
            )

    def test_vote_buttons_disabled_after_invalid_vote(self):
        """All vote buttons must be disabled after an invalid vote."""
        dom, state, card, _, _ = _setup('p1|food', False)
        apply_optimistic_vote(dom, state, 'p1|food', False)
        for i, btn in enumerate(card.vote_buttons):
            self.assertTrue(
                btn.disabled,
                f"Vote button {i} must be disabled after invalid vote.",
            )

    def test_vote_buttons_disabled_for_both_vote_values(self):
        """
        Regardless of isValid, vote buttons must always be disabled after the vote.
        """
        for is_valid in (True, False):
            with self.subTest(is_valid=is_valid):
                dom, state, card, _, _ = _setup('m|n', is_valid)
                apply_optimistic_vote(dom, state, 'm|n', is_valid)
                for btn in card.vote_buttons:
                    self.assertTrue(
                        btn.disabled,
                        f"Vote button must be disabled after vote (isValid={is_valid}).",
                    )

    def test_multiple_vote_buttons_all_disabled(self):
        """
        Even with more than 2 vote buttons (edge case), all must be disabled.
        """
        dom = FakeDom()
        state = ValidationState()
        # Build a card with 4 vote buttons
        cl = FakeClassList('pending')
        btns = [FakeVoteButton(data_key='k|v', data_valid='true') for _ in range(4)]
        card = FakeCard(answer_key='k|v', class_list=cl, vote_buttons=btns)
        dom.add_card(card)

        apply_optimistic_vote(dom, state, 'k|v', True)

        for i, btn in enumerate(card.vote_buttons):
            self.assertTrue(btn.disabled, f"Button {i} must be disabled.")


class TestUpdateCardUIMissingCard(unittest.TestCase):
    """
    **Property 11: Graceful no-op when card is not in the DOM.**
    **Validates: Requirements 10.2 (robustness)**

    ``updateCardUI`` must not raise an exception when the card is absent —
    mirroring the JS ``if (!card) return;`` guard.
    """

    def test_no_error_when_card_not_found(self):
        """applyOptimisticVote must not raise for unknown answer key."""
        dom = FakeDom()  # empty DOM
        state = ValidationState()
        try:
            apply_optimistic_vote(dom, state, 'nonexistent|key', True)
        except Exception as exc:
            self.fail(
                f"applyOptimisticVote raised {type(exc).__name__} for missing card: {exc}"
            )

    def test_state_still_updated_even_when_card_missing(self):
        """
        Even if the card element is not found, myVotes must still be updated —
        the state update is unconditional (before the DOM lookup in updateCardUI).
        """
        dom = FakeDom()  # empty DOM
        state = ValidationState()
        apply_optimistic_vote(dom, state, 'missing|key', True)
        self.assertIn(
            'missing|key',
            state.my_votes,
            "myVotes must be updated even when the DOM card element is missing.",
        )
        self.assertTrue(state.my_votes['missing|key'])

    def test_no_error_for_invalid_vote_on_missing_card(self):
        """applyOptimisticVote must not raise for unknown key with isValid=False."""
        dom = FakeDom()
        state = ValidationState()
        try:
            apply_optimistic_vote(dom, state, 'ghost|key', False)
        except Exception as exc:
            self.fail(f"Raised {type(exc).__name__} unexpectedly: {exc}")
        self.assertFalse(state.my_votes.get('ghost|key'))


class TestVoteIndicator(unittest.TestCase):
    """
    **Property 11 (part 4): Vote indicator element is set correctly.**
    **Validates: Requirements 10.2**

    After ``applyOptimisticVote``, a ``user-vote-indicator`` element must be
    present on the card with the correct class and text content.
    """

    def test_indicator_text_is_checkmark_for_valid_vote(self):
        """Vote indicator text must be '✓' for a valid vote."""
        dom, state, card, _, _ = _setup('a|sports', True)
        apply_optimistic_vote(dom, state, 'a|sports', True)
        self.assertEqual(
            card.vote_indicator_text,
            '✓',
            "Vote indicator text must be '✓' for isValid=True.",
        )

    def test_indicator_text_is_cross_for_invalid_vote(self):
        """Vote indicator text must be '✗' for an invalid vote."""
        dom, state, card, _, _ = _setup('b|food', False)
        apply_optimistic_vote(dom, state, 'b|food', False)
        self.assertEqual(
            card.vote_indicator_text,
            '✗',
            "Vote indicator text must be '✗' for isValid=False.",
        )

    def test_indicator_class_contains_valid_for_valid_vote(self):
        """Vote indicator class must include 'valid' for a valid vote."""
        dom, state, card, _, _ = _setup('c|animals', True)
        apply_optimistic_vote(dom, state, 'c|animals', True)
        self.assertIn(
            'valid',
            card.vote_indicator_class or '',
            "Vote indicator class must contain 'valid' for isValid=True.",
        )

    def test_indicator_class_contains_invalid_for_invalid_vote(self):
        """Vote indicator class must include 'invalid' for an invalid vote."""
        dom, state, card, _, _ = _setup('d|colors', False)
        apply_optimistic_vote(dom, state, 'd|colors', False)
        self.assertIn(
            'invalid',
            card.vote_indicator_class or '',
            "Vote indicator class must contain 'invalid' for isValid=False.",
        )

    def test_indicator_class_contains_user_vote_indicator(self):
        """Vote indicator class must always contain 'user-vote-indicator'."""
        for is_valid in (True, False):
            with self.subTest(is_valid=is_valid):
                dom, state, card, _, _ = _setup('e|places', is_valid)
                apply_optimistic_vote(dom, state, 'e|places', is_valid)
                self.assertIn(
                    'user-vote-indicator',
                    card.vote_indicator_class or '',
                    "Vote indicator class must contain 'user-vote-indicator' always.",
                )


class TestOptimisticVotePropertySweep(unittest.TestCase):
    """
    **Property 11: Random Property Sweep — CSS Update Always Synchronous**
    **Validates: Requirements 10.2**

    Generates many random (key, isValid) pairs and verifies that after
    calling ``applyOptimisticVote(key, isValid)``:
      - myVotes[key] === isValid
      - card does NOT have 'pending'
      - card HAS the correct class ('valid' or 'invalid')
      - card does NOT have the opposite class
      - vote buttons are disabled
      - the CSS update snapshot (taken before async) already shows the correct class
    """

    def _random_key(self, rng: random.Random) -> str:
        """Generate a random answer key in format 'playerName|encodedCat'."""
        player = ''.join(rng.choices(string.ascii_lowercase, k=rng.randint(3, 8)))
        cat = ''.join(rng.choices(string.ascii_lowercase + string.digits, k=rng.randint(3, 10)))
        return f'{player}|{cat}'

    def test_random_sweep_css_state_invariant(self):
        """
        Random sweep: 300 random (key, isValid) pairs.
        For each, verify that after applyOptimisticVote:
          - pending is gone
          - correct class is present
          - opposite class is absent
          - myVotes[key] === isValid
        """
        rng = random.Random(42)

        for i in range(300):
            key = self._random_key(rng)
            is_valid = rng.choice([True, False])

            with self.subTest(sample=i, key=key, is_valid=is_valid):
                dom, state, card, _, _ = _setup(key, is_valid)
                apply_optimistic_vote(dom, state, key, is_valid)

                # myVotes updated
                self.assertEqual(
                    state.my_votes.get(key),
                    is_valid,
                    f"[sample {i}] myVotes[{key!r}] must equal {is_valid}.",
                )

                # 'pending' removed
                self.assertFalse(
                    card.class_list.contains('pending'),
                    f"[sample {i}] 'pending' must be removed (key={key!r}).",
                )

                # Correct class added
                expected_class = 'valid' if is_valid else 'invalid'
                self.assertTrue(
                    card.class_list.contains(expected_class),
                    f"[sample {i}] '{expected_class}' must be present (key={key!r}).",
                )

                # Opposite class absent
                opposite_class = 'invalid' if is_valid else 'valid'
                self.assertFalse(
                    card.class_list.contains(opposite_class),
                    f"[sample {i}] '{opposite_class}' must be absent (key={key!r}).",
                )

    def test_random_sweep_buttons_disabled(self):
        """
        Random sweep: 200 samples — vote buttons must always be disabled
        after applyOptimisticVote, regardless of key or isValid.
        """
        rng = random.Random(77)

        for i in range(200):
            key = self._random_key(rng)
            is_valid = rng.choice([True, False])
            num_buttons = rng.randint(1, 4)

            with self.subTest(sample=i, key=key, is_valid=is_valid):
                dom = FakeDom()
                state = ValidationState()
                cl = FakeClassList('pending')
                btns = [FakeVoteButton(data_key=key, data_valid='true')
                        for _ in range(num_buttons)]
                card = FakeCard(answer_key=key, class_list=cl, vote_buttons=btns)
                dom.add_card(card)

                apply_optimistic_vote(dom, state, key, is_valid)

                for j, btn in enumerate(card.vote_buttons):
                    self.assertTrue(
                        btn.disabled,
                        f"[sample {i}] Vote button {j} must be disabled "
                        f"(key={key!r}, isValid={is_valid}).",
                    )

    def test_random_sweep_pre_async_snapshot_correct(self):
        """
        Random sweep: 200 samples — the CSS class snapshot taken BEFORE the
        async mutation always shows the correct class (proving synchronous update).
        """
        rng = random.Random(99)

        for i in range(200):
            key = self._random_key(rng)
            is_valid = rng.choice([True, False])

            with self.subTest(sample=i, key=key, is_valid=is_valid):
                dom, state, card, mutation_fn, async_calls = _setup(key, is_valid)
                vote_data = 'true' if is_valid else 'false'
                btn = FakeVoteButton(data_key=key, data_valid=vote_data)

                snapshot_classes, snapshot_votes = simulate_vote_button_click(
                    dom, state, btn, async_mutation_fn=mutation_fn
                )

                # The snapshot is taken AFTER synchronous update, BEFORE async
                expected_class = 'valid' if is_valid else 'invalid'
                self.assertIn(
                    expected_class,
                    snapshot_classes,
                    f"[sample {i}] Pre-async snapshot must contain '{expected_class}' "
                    f"(key={key!r}, isValid={is_valid}) — CSS update must be synchronous.",
                )
                self.assertNotIn(
                    'pending',
                    snapshot_classes,
                    f"[sample {i}] Pre-async snapshot must NOT contain 'pending' "
                    f"(key={key!r}) — pending must be removed synchronously.",
                )
                # myVotes was also updated synchronously
                self.assertEqual(
                    snapshot_votes.get(key),
                    is_valid,
                    f"[sample {i}] myVotes snapshot must equal isValid={is_valid} "
                    f"before async mutation fires.",
                )
                # Async WAS called (step 2 fired)
                self.assertEqual(
                    len(async_calls),
                    1,
                    f"[sample {i}] Async mutation must be called exactly once "
                    f"(step 2 of the click handler).",
                )

    def test_multiple_distinct_cards_independent(self):
        """
        Multiple cards in the DOM are updated independently — voting on card A
        does not affect card B.
        """
        rng = random.Random(55)
        dom = FakeDom()
        state = ValidationState()

        # Create 5 cards with random keys
        keys = [self._random_key(rng) for _ in range(5)]
        cards = {}
        for key in keys:
            card = _make_card(key)
            dom.add_card(card)
            cards[key] = card

        # Vote on each card with a random isValid
        vote_values = {key: rng.choice([True, False]) for key in keys}
        for key, is_valid in vote_values.items():
            apply_optimistic_vote(dom, state, key, is_valid)

        # Verify each card independently
        for key, is_valid in vote_values.items():
            with self.subTest(key=key, is_valid=is_valid):
                card = cards[key]
                expected = 'valid' if is_valid else 'invalid'
                opposite = 'invalid' if is_valid else 'valid'

                self.assertTrue(
                    card.class_list.contains(expected),
                    f"Card {key!r} must have '{expected}' class.",
                )
                self.assertFalse(
                    card.class_list.contains('pending'),
                    f"Card {key!r} must not have 'pending' class.",
                )
                self.assertFalse(
                    card.class_list.contains(opposite),
                    f"Card {key!r} must not have '{opposite}' class.",
                )
                self.assertEqual(state.my_votes[key], is_valid)


class TestUpdateCardUIFromPendingAndNonPendingStates(unittest.TestCase):
    """
    **Property 11: CSS update works correctly regardless of initial card state.**
    **Validates: Requirements 10.2**

    Cards may start in 'pending', 'valid', 'invalid', or a combination —
    the update must always result in exactly the correct state class.
    """

    def test_from_pending_to_valid(self):
        """Standard case: pending → valid."""
        dom = FakeDom()
        state = ValidationState()
        card = _make_card('k1|v', initial_classes=('pending',))
        dom.add_card(card)
        apply_optimistic_vote(dom, state, 'k1|v', True)
        self.assertFalse(card.class_list.contains('pending'))
        self.assertTrue(card.class_list.contains('valid'))

    def test_from_pending_to_invalid(self):
        """Standard case: pending → invalid."""
        dom = FakeDom()
        state = ValidationState()
        card = _make_card('k2|v', initial_classes=('pending',))
        dom.add_card(card)
        apply_optimistic_vote(dom, state, 'k2|v', False)
        self.assertFalse(card.class_list.contains('pending'))
        self.assertTrue(card.class_list.contains('invalid'))

    def test_from_valid_to_invalid_override(self):
        """
        Edge case: card already has 'valid' class — updateCardUI must still
        remove it and add 'invalid' (clean state transition).
        """
        dom = FakeDom()
        state = ValidationState()
        # Simulate a card that somehow starts in 'valid' state
        card = _make_card('k3|v', initial_classes=('valid',))
        dom.add_card(card)
        apply_optimistic_vote(dom, state, 'k3|v', False)
        self.assertFalse(card.class_list.contains('valid'),
                         "Old 'valid' class must be removed.")
        self.assertTrue(card.class_list.contains('invalid'))
        self.assertFalse(card.class_list.contains('pending'))

    def test_from_invalid_to_valid_override(self):
        """
        Edge case: card starts in 'invalid' — updateCardUI removes 'invalid'
        and adds 'valid'.
        """
        dom = FakeDom()
        state = ValidationState()
        card = _make_card('k4|v', initial_classes=('invalid',))
        dom.add_card(card)
        apply_optimistic_vote(dom, state, 'k4|v', True)
        self.assertFalse(card.class_list.contains('invalid'))
        self.assertTrue(card.class_list.contains('valid'))

    def test_all_three_initial_classes_cleared(self):
        """
        Edge case: card starts with all three state classes simultaneously —
        only the correct one should remain after updateCardUI.
        """
        dom = FakeDom()
        state = ValidationState()
        # Artificially set all three classes
        card = _make_card('k5|v', initial_classes=('pending', 'valid', 'invalid'))
        dom.add_card(card)
        apply_optimistic_vote(dom, state, 'k5|v', True)

        self.assertTrue(card.class_list.contains('valid'))
        self.assertFalse(card.class_list.contains('invalid'))
        self.assertFalse(card.class_list.contains('pending'))

    def test_extra_classes_preserved(self):
        """
        Non-state CSS classes (e.g. 'list-group-item', 'mb-2') must NOT be
        removed by updateCardUI — only state classes are touched.
        """
        dom = FakeDom()
        state = ValidationState()
        card = _make_card('k6|v', initial_classes=('pending', 'list-group-item', 'mb-2'))
        dom.add_card(card)
        apply_optimistic_vote(dom, state, 'k6|v', True)
        # State classes updated correctly
        self.assertTrue(card.class_list.contains('valid'))
        self.assertFalse(card.class_list.contains('pending'))
        # Non-state classes preserved
        self.assertTrue(
            card.class_list.contains('list-group-item'),
            "Non-state class 'list-group-item' must be preserved.",
        )
        self.assertTrue(
            card.class_list.contains('mb-2'),
            "Non-state class 'mb-2' must be preserved.",
        )


if __name__ == '__main__':
    unittest.main()
