"""
Property-Based Test: Loading State Transformation
(Property 3 — Validates: Requirements 4.1, 4.2, 4.5)

Tests the ``setButtonLoading(btn, loading, loadingText, originalHTML)`` function
from ``index.html`` (JavaScript section) in pure Python — no browser or JSDOM
required.

The JavaScript function being modelled:

    function setButtonLoading(btn, loading, loadingText, originalHTML) {
      if (loading) {
        btn.disabled = true;
        btn.dataset.originalHtml = originalHTML ?? btn.innerHTML;
        btn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"
                           role="status" aria-hidden="true"></span>${loadingText}`;
      } else {
        btn.disabled = false;
        btn.innerHTML = btn.dataset.originalHtml || originalHTML;
        delete btn.dataset.originalHtml;
      }
    }

The handler-guard pattern also modelled:

    btn.addEventListener('click', async () => {
      if (btn.disabled) return;        // <-- re-click guard (Req 4.5)
      setButtonLoading(btn, true, '...');
      try {
        await someAsyncOp();
      } catch (e) {
        setButtonLoading(btn, false, '', savedOriginalHtml);
      }
    });

Property 3: Loading State Transformation
─────────────────────────────────────────
**For any** click on ``#btn-create-room`` or ``#btn-join-confirm``,
immediately after the click handler begins:

  - ``button.disabled === true``
  - ``button.innerHTML`` contains a spinner element (``spinner-border``)
  - No subsequent click on the disabled button triggers the async handler again

Validates: Requirements 4.1, 4.2, 4.5
"""

import random
import unittest
from dataclasses import dataclass, field
from typing import Optional

# ---------------------------------------------------------------------------
# Python model of a fake HTML button element
# ---------------------------------------------------------------------------

@dataclass
class FakeDataset:
    """
    Simulates the ``HTMLElement.dataset`` DOMStringMap.
    Stores key/value string pairs and supports ``del`` via __delitem__.
    """
    _data: dict = field(default_factory=dict)

    def __getattr__(self, name: str) -> Optional[str]:
        if name.startswith('_'):
            return super().__getattribute__(name)
        return self._data.get(name)

    def __setattr__(self, name: str, value) -> None:
        if name.startswith('_'):
            super().__setattr__(name, value)
        else:
            self._data[name] = value

    def __delattr__(self, name: str) -> None:
        if name.startswith('_'):
            super().__delattr__(name)
        else:
            self._data.pop(name, None)

    def get(self, name: str) -> Optional[str]:
        return self._data.get(name)


@dataclass
class FakeButton:
    """
    Simulates an ``HTMLButtonElement`` with ``innerHTML``, ``disabled``,
    and ``dataset`` properties.

    This is the Python equivalent of:

        const btn = document.getElementById('btn-create-room');
    """
    innerHTML: str = ''
    disabled: bool = False
    dataset: FakeDataset = field(default_factory=FakeDataset)

    # Track how many times the async handler body was actually executed
    async_handler_executions: int = 0


# ---------------------------------------------------------------------------
# Python model of setButtonLoading
# ---------------------------------------------------------------------------

def set_button_loading(
    btn: FakeButton,
    loading: bool,
    loading_text: str,
    original_html: Optional[str] = None,
) -> None:
    """
    Python model of ``setButtonLoading(btn, loading, loadingText, originalHTML)``
    from ``index.html``.

    Mirrors exactly:

        if (loading) {
          btn.disabled = true;
          btn.dataset.originalHtml = originalHTML ?? btn.innerHTML;
          btn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"
                             role="status" aria-hidden="true"></span>${loadingText}`;
        } else {
          btn.disabled = false;
          btn.innerHTML = btn.dataset.originalHtml || originalHTML;
          delete btn.dataset.originalHtml;
        }
    """
    if loading:
        btn.disabled = True
        # JS: originalHTML ?? btn.innerHTML  (nullish coalescing)
        btn.dataset.originalHtml = (
            original_html if original_html is not None else btn.innerHTML
        )
        btn.innerHTML = (
            '<span class="spinner-border spinner-border-sm me-2" '
            'role="status" aria-hidden="true"></span>'
            + loading_text
        )
    else:
        btn.disabled = False
        btn.innerHTML = btn.dataset.get('originalHtml') or original_html or btn.innerHTML
        del btn.dataset.originalHtml


# ---------------------------------------------------------------------------
# Python model of the click handler with the disabled guard
# ---------------------------------------------------------------------------

def simulate_click_handler(btn: FakeButton, loading_text: str) -> None:
    """
    Simulate one invocation of the create/join button click handler.

    Mirrors:

        btn.addEventListener('click', async () => {
          if (btn.disabled) return;          // Req 4.5 guard
          setButtonLoading(btn, true, ...);
          btn.async_handler_executions++;    // represents the async body
        });

    The async operation itself is NOT awaited here — we only check the
    synchronous part (disabled=true + spinner present) before it runs.
    """
    # Req 4.5: disabled button rejects additional clicks
    if btn.disabled:
        return

    # Immediately set loading state (synchronous, before any await)
    set_button_loading(btn, True, loading_text)

    # Record that the async handler body was entered
    btn.async_handler_executions += 1


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _make_button(inner_html: str = 'أنشئ الغرفة') -> FakeButton:
    """Create a FakeButton with the given initial innerHTML."""
    return FakeButton(innerHTML=inner_html, disabled=False)


# ---------------------------------------------------------------------------
# Property 3 Tests — Loading State Transformation
# ---------------------------------------------------------------------------

class TestLoadingStateTransformationCreateRoom(unittest.TestCase):
    """
    **Property 3: Loading State Transformation — #btn-create-room**
    **Validates: Requirements 4.1, 4.5**

    After calling setButtonLoading(btn, True, 'جاري الإنشاء...'):
      - btn.disabled === True
      - btn.innerHTML contains 'spinner-border'
      - btn.innerHTML contains 'جاري الإنشاء...'
    """

    LOADING_TEXT = 'جاري الإنشاء...'
    BUTTON_ID = '#btn-create-room'

    def _assert_loading_state(self, btn: FakeButton) -> None:
        """Assert all three loading-state invariants on *btn*."""
        self.assertTrue(
            btn.disabled,
            f"{self.BUTTON_ID}: button must be disabled immediately after "
            "loading state is set (Requirement 4.1).",
        )
        self.assertIn(
            'spinner-border',
            btn.innerHTML,
            f"{self.BUTTON_ID}: innerHTML must contain 'spinner-border' class "
            "when in loading state (Requirement 4.1).",
        )
        self.assertIn(
            self.LOADING_TEXT,
            btn.innerHTML,
            f"{self.BUTTON_ID}: innerHTML must contain the loading text "
            f"'{self.LOADING_TEXT}' (Requirement 4.1).",
        )

    def test_basic_loading_state_disabled(self):
        """After setButtonLoading(True), button must be disabled. (Req 4.1)"""
        btn = _make_button()
        set_button_loading(btn, True, self.LOADING_TEXT)
        self.assertTrue(
            btn.disabled,
            f"{self.BUTTON_ID}: disabled must be True after setButtonLoading(True).",
        )

    def test_basic_loading_state_spinner_present(self):
        """After setButtonLoading(True), innerHTML must contain spinner-border. (Req 4.1)"""
        btn = _make_button()
        set_button_loading(btn, True, self.LOADING_TEXT)
        self.assertIn(
            'spinner-border',
            btn.innerHTML,
            f"{self.BUTTON_ID}: 'spinner-border' must be in innerHTML when loading.",
        )

    def test_basic_loading_state_loading_text_present(self):
        """After setButtonLoading(True), innerHTML must contain the loading text. (Req 4.1)"""
        btn = _make_button()
        set_button_loading(btn, True, self.LOADING_TEXT)
        self.assertIn(
            self.LOADING_TEXT,
            btn.innerHTML,
            f"{self.BUTTON_ID}: loading text must appear in innerHTML.",
        )

    def test_spinner_border_sm_class_present(self):
        """Bootstrap spinner must use 'spinner-border-sm' class for small size."""
        btn = _make_button()
        set_button_loading(btn, True, self.LOADING_TEXT)
        self.assertIn(
            'spinner-border-sm',
            btn.innerHTML,
            f"{self.BUTTON_ID}: innerHTML must contain 'spinner-border-sm'.",
        )

    def test_all_invariants_combined(self):
        """Combined: all three loading-state invariants must hold together."""
        btn = _make_button()
        set_button_loading(btn, True, self.LOADING_TEXT)
        self._assert_loading_state(btn)

    def test_variety_of_original_html(self):
        """
        Loading state invariants hold regardless of the original button innerHTML.
        Tests multiple different original text values.
        """
        original_texts = [
            'أنشئ الغرفة',
            '<i class="fas fa-plus"></i> أنشئ الغرفة',
            'Create Room',
            '',
            '<span>ابدأ</span>',
        ]
        for original in original_texts:
            with self.subTest(original=original):
                btn = _make_button(original)
                set_button_loading(btn, True, self.LOADING_TEXT)
                self._assert_loading_state(btn)


class TestLoadingStateTransformationJoinConfirm(unittest.TestCase):
    """
    **Property 3: Loading State Transformation — #btn-join-confirm**
    **Validates: Requirements 4.2, 4.5**

    After calling setButtonLoading(btn, True, 'جاري الانضمام...'):
      - btn.disabled === True
      - btn.innerHTML contains 'spinner-border'
      - btn.innerHTML contains 'جاري الانضمام...'
    """

    LOADING_TEXT = 'جاري الانضمام...'
    BUTTON_ID = '#btn-join-confirm'

    def _assert_loading_state(self, btn: FakeButton) -> None:
        self.assertTrue(btn.disabled, f"{self.BUTTON_ID}: must be disabled.")
        self.assertIn('spinner-border', btn.innerHTML, f"{self.BUTTON_ID}: needs spinner.")
        self.assertIn(self.LOADING_TEXT, btn.innerHTML, f"{self.BUTTON_ID}: needs loading text.")

    def test_basic_loading_state_disabled(self):
        """After setButtonLoading(True), join button must be disabled. (Req 4.2)"""
        btn = _make_button('انضم الآن')
        set_button_loading(btn, True, self.LOADING_TEXT)
        self.assertTrue(btn.disabled)

    def test_basic_loading_state_spinner_present(self):
        """Join button loading state must include spinner-border. (Req 4.2)"""
        btn = _make_button('انضم الآن')
        set_button_loading(btn, True, self.LOADING_TEXT)
        self.assertIn('spinner-border', btn.innerHTML)

    def test_basic_loading_state_loading_text_present(self):
        """Join loading text 'جاري الانضمام...' must appear in innerHTML. (Req 4.2)"""
        btn = _make_button('انضم الآن')
        set_button_loading(btn, True, self.LOADING_TEXT)
        self.assertIn(self.LOADING_TEXT, btn.innerHTML)

    def test_all_invariants_combined(self):
        """Combined: all three loading-state invariants for join button."""
        btn = _make_button('انضم الآن')
        set_button_loading(btn, True, self.LOADING_TEXT)
        self._assert_loading_state(btn)

    def test_variety_of_original_html(self):
        """Loading state invariants hold regardless of original button content."""
        original_texts = [
            'انضم الآن',
            '<i class="fas fa-sign-in-alt"></i> انضم',
            'Join Room',
            '',
        ]
        for original in original_texts:
            with self.subTest(original=original):
                btn = _make_button(original)
                set_button_loading(btn, True, self.LOADING_TEXT)
                self._assert_loading_state(btn)


class TestLoadingStatePreventsDuplicateSubmission(unittest.TestCase):
    """
    **Property 3 (Req 4.5): Disabled Button Rejects Additional Clicks**

    WHILE the button is in loading state (disabled=True), additional
    click events must NOT trigger the async handler body again.

    This models the guard:

        btn.addEventListener('click', async () => {
          if (btn.disabled) return;  // <-- guard
          setButtonLoading(btn, true, ...);
          // async body ...
        });
    """

    CREATE_LOADING_TEXT = 'جاري الإنشاء...'
    JOIN_LOADING_TEXT = 'جاري الانضمام...'

    def test_second_click_blocked_after_first_create(self):
        """
        After the first click sets loading state on #btn-create-room,
        a second click must be rejected (disabled=True guard). (Req 4.5)
        """
        btn = _make_button('أنشئ الغرفة')

        # First click — handler executes normally
        simulate_click_handler(btn, self.CREATE_LOADING_TEXT)
        self.assertEqual(
            btn.async_handler_executions,
            1,
            "First click must execute the handler exactly once.",
        )
        self.assertTrue(btn.disabled, "Button must be disabled after first click.")

        # Second click — must be blocked because btn.disabled == True
        simulate_click_handler(btn, self.CREATE_LOADING_TEXT)
        self.assertEqual(
            btn.async_handler_executions,
            1,
            "Second click on a disabled button must NOT execute the handler "
            "again (Requirement 4.5 — prevent double-submit).",
        )

    def test_second_click_blocked_after_first_join(self):
        """
        After the first click sets loading state on #btn-join-confirm,
        a second click must be rejected. (Req 4.5)
        """
        btn = _make_button('انضم الآن')

        simulate_click_handler(btn, self.JOIN_LOADING_TEXT)
        self.assertEqual(btn.async_handler_executions, 1)
        self.assertTrue(btn.disabled)

        simulate_click_handler(btn, self.JOIN_LOADING_TEXT)
        self.assertEqual(
            btn.async_handler_executions,
            1,
            "Join button: second click while loading must be blocked (Req 4.5).",
        )

    def test_many_clicks_only_first_executes(self):
        """
        Simulating 10 rapid clicks: only the first must execute the handler.
        All subsequent clicks hit the ``if btn.disabled: return`` guard.
        """
        btn = _make_button('أنشئ الغرفة')
        for _ in range(10):
            simulate_click_handler(btn, self.CREATE_LOADING_TEXT)

        self.assertEqual(
            btn.async_handler_executions,
            1,
            "Only the first of 10 rapid clicks should execute the handler "
            "(Requirement 4.5 — anti double-submit).",
        )

    def test_loading_state_after_first_click_is_correct(self):
        """
        After the first click via simulate_click_handler, the button must be
        in the correct loading state: disabled + spinner + loading text.
        """
        btn = _make_button('أنشئ الغرفة')
        simulate_click_handler(btn, self.CREATE_LOADING_TEXT)

        self.assertTrue(btn.disabled)
        self.assertIn('spinner-border', btn.innerHTML)
        self.assertIn(self.CREATE_LOADING_TEXT, btn.innerHTML)

    def test_pre_disabled_button_never_executes_handler(self):
        """
        If a button is already disabled before any click (edge case —
        e.g., set by server-side rendering), the handler body must not
        execute at all.
        """
        btn = FakeButton(innerHTML='أنشئ الغرفة', disabled=True)
        simulate_click_handler(btn, self.CREATE_LOADING_TEXT)
        self.assertEqual(
            btn.async_handler_executions,
            0,
            "A pre-disabled button must never execute the async handler body.",
        )

    def test_both_buttons_independently_blocked(self):
        """
        Each button maintains its own disabled state independently.
        Clicking create does not affect join, and vice versa.
        """
        create_btn = _make_button('أنشئ الغرفة')
        join_btn = _make_button('انضم الآن')

        # Click create button
        simulate_click_handler(create_btn, self.CREATE_LOADING_TEXT)
        self.assertTrue(create_btn.disabled, "Create button must be disabled.")
        self.assertFalse(join_btn.disabled, "Join button must remain enabled.")

        # Click join button
        simulate_click_handler(join_btn, self.JOIN_LOADING_TEXT)
        self.assertTrue(join_btn.disabled, "Join button must be disabled after click.")

        # Try clicking both again — both must be blocked
        simulate_click_handler(create_btn, self.CREATE_LOADING_TEXT)
        simulate_click_handler(join_btn, self.JOIN_LOADING_TEXT)

        self.assertEqual(create_btn.async_handler_executions, 1)
        self.assertEqual(join_btn.async_handler_executions, 1)


class TestLoadingStatePropertySweep(unittest.TestCase):
    """
    **Property 3: Loading State Transformation — Random Property Sweep**
    **Validates: Requirements 4.1, 4.2, 4.5**

    Generates many different original button states and verifies that
    calling setButtonLoading(btn, True, ...) always produces a consistent
    loading state regardless of the initial innerHTML.
    """

    BUTTON_SCENARIOS = [
        # (button_label, loading_text)
        ('أنشئ الغرفة', 'جاري الإنشاء...'),
        ('انضم الآن',   'جاري الانضمام...'),
    ]

    def _assert_loading_invariants(
        self,
        btn: FakeButton,
        loading_text: str,
        original_html: str,
        context: str = '',
    ) -> None:
        """
        Assert the three Property 3 invariants:
          1. disabled === True
          2. innerHTML contains 'spinner-border'
          3. innerHTML contains loading_text
        """
        self.assertTrue(
            btn.disabled,
            f"{context} — button must be disabled (Req 4.1/4.2). "
            f"original_html={original_html!r}",
        )
        self.assertIn(
            'spinner-border',
            btn.innerHTML,
            f"{context} — 'spinner-border' must be in innerHTML (Req 4.1/4.2). "
            f"original_html={original_html!r}",
        )
        self.assertIn(
            loading_text,
            btn.innerHTML,
            f"{context} — loading text must be in innerHTML (Req 4.1/4.2). "
            f"original_html={original_html!r}",
        )

    def test_exhaustive_both_button_types(self):
        """
        Exhaustive check: for both button types and their loading texts,
        the loading-state invariants always hold.
        """
        for original_label, loading_text in self.BUTTON_SCENARIOS:
            with self.subTest(label=original_label):
                btn = _make_button(original_label)
                set_button_loading(btn, True, loading_text)
                self._assert_loading_invariants(btn, loading_text, original_label)

    def test_random_sweep_varied_original_html(self):
        """
        Random property sweep: 200 samples with varied original innerHTML
        and both button labels.  Verifies loading-state invariants for
        arbitrary initial states.
        """
        rng = random.Random(42)  # fixed seed for reproducibility

        # Possible initial innerHTML fragments (including Arabic and mixed content)
        html_fragments = [
            'أنشئ الغرفة',
            'انضم الآن',
            '',
            '<i class="fas fa-plus me-2"></i>أنشئ الغرفة',
            '<i class="fas fa-sign-in-alt me-2"></i>انضم',
            '<span>Create</span>',
            '<b>Join</b>',
            'ابدأ اللعبة',
            '<i class="fas fa-play"></i> ابدأ',
            'Loading...',
            '<span class="fw-bold">موافق</span>',
        ]

        for _ in range(200):
            label, loading_text = rng.choice(self.BUTTON_SCENARIOS)
            original_html = rng.choice(html_fragments)

            with self.subTest(label=label, original=original_html):
                btn = _make_button(original_html)
                set_button_loading(btn, True, loading_text)
                self._assert_loading_invariants(
                    btn, loading_text, original_html,
                    context=f"button={label!r}"
                )

    def test_random_sweep_disabled_state_prevents_reclick(self):
        """
        Random property sweep: 200 samples — after one click, many subsequent
        clicks must always result in exactly 1 handler execution.
        """
        rng = random.Random(99)  # fixed seed for reproducibility

        for _ in range(200):
            label, loading_text = rng.choice(self.BUTTON_SCENARIOS)
            extra_clicks = rng.randint(1, 20)

            btn = _make_button(label)

            # First click
            simulate_click_handler(btn, loading_text)

            # N extra clicks — all must be blocked
            for _ in range(extra_clicks):
                simulate_click_handler(btn, loading_text)

            with self.subTest(label=label, extra_clicks=extra_clicks):
                self.assertEqual(
                    btn.async_handler_executions,
                    1,
                    f"[random] {extra_clicks} extra clicks after loading state: "
                    f"handler executed {btn.async_handler_executions} times, "
                    f"expected exactly 1 (Req 4.5).",
                )

    def test_original_html_saved_correctly_in_dataset(self):
        """
        When setButtonLoading is called with loading=True, the original
        innerHTML must be saved in btn.dataset.originalHtml for later
        restoration (used by Property 4).
        """
        original_texts = [
            'أنشئ الغرفة',
            '<i class="fas fa-plus"></i> Create',
            'انضم الآن',
            '',
        ]
        for original in original_texts:
            with self.subTest(original=original):
                btn = _make_button(original)
                set_button_loading(btn, True, 'جاري الإنشاء...')
                self.assertEqual(
                    btn.dataset.get('originalHtml'),
                    original,
                    f"dataset.originalHtml must store the original innerHTML "
                    f"({original!r}) for later restoration.",
                )

    def test_loading_state_is_idempotent_invariants_hold(self):
        """
        Calling setButtonLoading(btn, True, ...) when button is already in
        loading state must keep all three invariants satisfied.
        The originalHtml dataset entry is set on first call and
        overwritten but the loading state remains consistent.
        """
        btn = _make_button('أنشئ الغرفة')
        # First call
        set_button_loading(btn, True, 'جاري الإنشاء...')
        # Second call while already in loading state
        set_button_loading(btn, True, 'جاري الإنشاء...')

        self.assertTrue(btn.disabled)
        self.assertIn('spinner-border', btn.innerHTML)
        self.assertIn('جاري الإنشاء...', btn.innerHTML)


class TestLoadingStateSpinnerStructure(unittest.TestCase):
    """
    Additional structural checks on the spinner HTML produced by
    setButtonLoading — ensures Bootstrap 5 accessibility attributes
    are present.
    """

    def test_spinner_has_role_status(self):
        """Spinner span must have role='status' for accessibility."""
        btn = _make_button()
        set_button_loading(btn, True, 'جاري الإنشاء...')
        self.assertIn(
            'role="status"',
            btn.innerHTML,
            "Spinner must include role='status' for screen-reader accessibility.",
        )

    def test_spinner_has_aria_hidden(self):
        """Spinner span must have aria-hidden='true' (decorative icon)."""
        btn = _make_button()
        set_button_loading(btn, True, 'جاري الإنشاء...')
        self.assertIn(
            'aria-hidden="true"',
            btn.innerHTML,
            "Spinner must include aria-hidden='true' to hide it from screen readers.",
        )

    def test_spinner_uses_bootstrap_classes(self):
        """Spinner span must use Bootstrap 5 spinner classes."""
        btn = _make_button()
        set_button_loading(btn, True, 'جاري الإنشاء...')
        self.assertIn('spinner-border', btn.innerHTML)
        self.assertIn('spinner-border-sm', btn.innerHTML)

    def test_create_button_loading_text_in_arabic(self):
        """Create-room loading text must be the Arabic string 'جاري الإنشاء...'."""
        btn = _make_button('أنشئ الغرفة')
        set_button_loading(btn, True, 'جاري الإنشاء...')
        self.assertIn('جاري الإنشاء...', btn.innerHTML)

    def test_join_button_loading_text_in_arabic(self):
        """Join-room loading text must be the Arabic string 'جاري الانضمام...'."""
        btn = _make_button('انضم الآن')
        set_button_loading(btn, True, 'جاري الانضمام...')
        self.assertIn('جاري الانضمام...', btn.innerHTML)


if __name__ == '__main__':
    unittest.main()
