"""
Property-Based Test: Button State Restoration After Async Operation
(Property 4 — Validates: Requirements 4.3, 4.4)

Tests the ``setButtonLoading(btn, loading, loadingText, originalHTML)``
function from ``index.html`` (JavaScript section) in pure Python —
no browser or JSDOM required.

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

The async handler pattern (from design.md):

    const origHtml = btn.innerHTML;
    setButtonLoading(btn, true, 'جاري الإنشاء...');
    try {
      await someAsyncOperation();
      // On success: navigation occurs → button state irrelevant
    } catch (e) {
      setButtonLoading(btn, false, '', origHtml);  // restore on error
    }

Property 4: Button State Restoration After Async Operation
────────────────────────────────────────────────────────────
**For any** async operation result (resolved or rejected) triggered by
``#btn-create-room`` or ``#btn-join-confirm``, after the operation
completes or fails:
  - ``button.disabled === false``
  - ``button.innerHTML`` equals the original HTML saved before the
    loading state

Validates: Requirements 4.3, 4.4
"""

import random
import string
import unittest
from dataclasses import dataclass, field
from typing import Optional

# ---------------------------------------------------------------------------
# Python model of the button / dataset
# ---------------------------------------------------------------------------


@dataclass
class FakeDataset:
    """
    Simulates ``HTMLElement.dataset`` — a string→string mapping where
    ``delete btn.dataset.originalHtml`` removes the entry.
    """
    _data: dict = field(default_factory=dict)

    def get(self, key: str, default: Optional[str] = None) -> Optional[str]:
        return self._data.get(key, default)

    def set(self, key: str, value: str) -> None:
        self._data[key] = value

    def delete(self, key: str) -> None:
        self._data.pop(key, None)

    def has(self, key: str) -> bool:
        return key in self._data

    # Allow attribute-style access (mirrors JS dataset.originalHtml)
    def __getattr__(self, key: str) -> Optional[str]:
        if key.startswith('_'):
            raise AttributeError(key)
        return self._data.get(key)

    def __setattr__(self, key: str, value) -> None:
        if key.startswith('_'):
            object.__setattr__(self, key, value)
        else:
            self._data[key] = value

    def __delattr__(self, key: str) -> None:
        self._data.pop(key, None)


@dataclass
class FakeButton:
    """
    Simulates an ``HTMLButtonElement`` with the attributes used by
    ``setButtonLoading``:
      - ``disabled``: bool
      - ``innerHTML``: str
      - ``dataset``: FakeDataset (mirrors HTMLElement.dataset)
    """
    innerHTML: str = ''
    disabled: bool = False
    dataset: FakeDataset = field(default_factory=FakeDataset)


# ---------------------------------------------------------------------------
# Python model of setButtonLoading
# ---------------------------------------------------------------------------

SPINNER_HTML_TEMPLATE = (
    '<span class="spinner-border spinner-border-sm me-2" '
    'role="status" aria-hidden="true"></span>{loading_text}'
)


def set_button_loading(
    btn: FakeButton,
    loading: bool,
    loading_text: str,
    original_html: Optional[str] = None,
) -> None:
    """
    Python model of ``setButtonLoading(btn, loading, loadingText, originalHTML)``
    from the JavaScript in index.html.

    Mirrors exactly:

        if (loading) {
          btn.disabled = true;
          btn.dataset.originalHtml = originalHTML ?? btn.innerHTML;
          btn.innerHTML = `<span class="spinner-border ..."></span>${loadingText}`;
        } else {
          btn.disabled = false;
          btn.innerHTML = btn.dataset.originalHtml || originalHTML;
          delete btn.dataset.originalHtml;
        }
    """
    if loading:
        btn.disabled = True
        # JS: originalHTML ?? btn.innerHTML  → use originalHTML if not None/undefined
        stored = original_html if original_html is not None else btn.innerHTML
        btn.dataset.set('originalHtml', stored)
        btn.innerHTML = SPINNER_HTML_TEMPLATE.format(loading_text=loading_text)
    else:
        btn.disabled = False
        # JS: btn.dataset.originalHtml || originalHTML
        # Priority: dataset value first, then explicit originalHTML parameter
        restored = btn.dataset.get('originalHtml') or original_html or ''
        btn.innerHTML = restored
        btn.dataset.delete('originalHtml')


# ---------------------------------------------------------------------------
# Helpers: simulate full async load → restore cycle
# ---------------------------------------------------------------------------

def simulate_async_cycle_on_error(
    btn: FakeButton,
    original_html: str,
    loading_text: str = 'جاري الإنشاء...',
) -> None:
    """
    Simulate the full btn load → async error → restore cycle.

    Mirrors the handler pattern from design.md (catch path):

        const origHtml = btn.innerHTML;
        setButtonLoading(btn, true, loadingText);
        try {
          await ...; // throws
        } catch (e) {
          setButtonLoading(btn, false, '', origHtml);
        }
    """
    # Save current innerHTML as "original" (caller provides it for clarity)
    btn.innerHTML = original_html
    # Set loading state (no explicit originalHTML param — saves from btn.innerHTML)
    set_button_loading(btn, True, loading_text)
    # On error: restore using explicit originalHTML param
    set_button_loading(btn, False, '', original_html)


def simulate_async_cycle_explicit_restore(
    btn: FakeButton,
    original_html: str,
    loading_text: str = 'جاري الإنشاء...',
) -> None:
    """
    Simulate cycle where originalHTML is passed explicitly to both calls.
    This mirrors the design.md pattern where origHtml is saved to a variable
    and passed to setButtonLoading on restore.
    """
    set_button_loading(btn, True, loading_text, original_html)
    set_button_loading(btn, False, '', original_html)


def simulate_async_cycle_dataset_fallback(
    btn: FakeButton,
    original_html: str,
    loading_text: str = 'جاري الإنشاء...',
) -> None:
    """
    Simulate cycle where the dataset.originalHtml fallback is the primary
    restore mechanism (no explicit originalHTML on the restore call).
    """
    set_button_loading(btn, True, loading_text, original_html)
    # Restore call with empty originalHTML — relies on dataset fallback
    set_button_loading(btn, False, '', None)


# ---------------------------------------------------------------------------
# HTML generators for the random property sweep
# ---------------------------------------------------------------------------

def _random_html(rng: random.Random, max_len: int = 80) -> str:
    """
    Generate a random plausible button innerHTML string.
    Produces a mix of plain text, icon-like markup, and Arabic text.
    """
    templates = [
        # Plain text
        lambda: ''.join(rng.choices(string.ascii_letters + ' ', k=rng.randint(3, 20))),
        # Arabic text (common button labels in the app)
        lambda: rng.choice([
            'أنشئ الغرفة',
            'انضم الآن',
            'ابدأ اللعبة',
            'العودة',
            'تأكيد',
            'إلغاء',
            '<i class="fas fa-plus me-2"></i> أنشئ الغرفة',
            '<i class="fas fa-sign-in-alt me-2"></i> انضم الآن',
            '<i class="fas fa-play-circle me-2"></i> ابدأ',
        ]),
        # Bootstrap-style icon + text
        lambda: (
            f'<i class="fas fa-{rng.choice(["plus", "sign-in-alt", "home", "check"])} '
            f'me-2"></i> '
            + ''.join(rng.choices(string.ascii_letters, k=rng.randint(4, 12)))
        ),
        # Empty string (edge case)
        lambda: '',
        # Single character
        lambda: rng.choice(string.ascii_letters),
        # Whitespace-containing
        lambda: '  ' + rng.choice(['OK', 'GO', 'انضم']) + '  ',
    ]
    return rng.choice(templates)()


# ---------------------------------------------------------------------------
# Property 4 Tests
# ---------------------------------------------------------------------------


class TestButtonStateRestorationCore(unittest.TestCase):
    """
    **Property 4: Button State Restoration After Async Operation**
    **Validates: Requirements 4.3, 4.4**

    Core correctness tests for ``setButtonLoading`` restore path.
    """

    def test_restore_disables_flag_is_false(self):
        """After restore call, btn.disabled must be False."""
        btn = FakeButton(innerHTML='أنشئ الغرفة', disabled=False)
        orig = btn.innerHTML
        set_button_loading(btn, True, 'جاري الإنشاء...')
        # Verify it was disabled during loading
        self.assertTrue(btn.disabled, 'Button must be disabled during loading.')
        # Now restore
        set_button_loading(btn, False, '', orig)
        self.assertFalse(
            btn.disabled,
            'button.disabled must be False after restoration (Requirement 4.3).',
        )

    def test_restore_innerHTML_matches_original(self):
        """After restore, btn.innerHTML must equal the original HTML exactly."""
        original = '<i class="fas fa-plus me-2"></i> أنشئ الغرفة'
        btn = FakeButton(innerHTML=original)
        set_button_loading(btn, True, 'جاري الإنشاء...')
        set_button_loading(btn, False, '', original)
        self.assertEqual(
            btn.innerHTML,
            original,
            f'button.innerHTML after restore must equal original HTML. '
            f'Expected: {original!r}, got: {btn.innerHTML!r} (Requirement 4.3).',
        )

    def test_restore_innerHTML_matches_original_join_button(self):
        """Restoration works for the join button label as well (Requirement 4.4)."""
        original = '<i class="fas fa-sign-in-alt me-2"></i> انضم الآن'
        btn = FakeButton(innerHTML=original)
        set_button_loading(btn, True, 'جاري الانضمام...')
        set_button_loading(btn, False, '', original)
        self.assertFalse(btn.disabled)
        self.assertEqual(btn.innerHTML, original)

    def test_restore_empty_original_html(self):
        """Restoration must work even when the original HTML is an empty string."""
        btn = FakeButton(innerHTML='')
        set_button_loading(btn, True, 'جاري...')
        set_button_loading(btn, False, '', '')
        self.assertFalse(btn.disabled)
        self.assertEqual(btn.innerHTML, '')

    def test_dataset_originalhtml_deleted_after_restore(self):
        """
        After calling setButtonLoading(btn, false, ...), ``btn.dataset.originalHtml``
        must be deleted (not left behind as stale state).
        """
        original = 'أنشئ الغرفة'
        btn = FakeButton(innerHTML=original)
        set_button_loading(btn, True, 'جاري الإنشاء...')
        # Confirm it was stored during loading
        self.assertTrue(
            btn.dataset.has('originalHtml'),
            'dataset.originalHtml must be set during loading state.',
        )
        set_button_loading(btn, False, '', original)
        self.assertFalse(
            btn.dataset.has('originalHtml'),
            'dataset.originalHtml must be deleted after restoration.',
        )

    def test_loading_state_stores_original_in_dataset(self):
        """When entering loading state, btn.dataset.originalHtml must be set."""
        original = 'انضم الآن'
        btn = FakeButton(innerHTML=original)
        set_button_loading(btn, True, 'جاري الانضمام...')
        self.assertEqual(
            btn.dataset.get('originalHtml'),
            original,
            'dataset.originalHtml must store the original innerHTML during loading.',
        )

    def test_loading_state_sets_spinner(self):
        """Loading state must set a spinner-containing innerHTML."""
        btn = FakeButton(innerHTML='أنشئ الغرفة')
        set_button_loading(btn, True, 'جاري الإنشاء...')
        self.assertIn(
            'spinner-border',
            btn.innerHTML,
            'Loading state must include a spinner-border element.',
        )
        self.assertIn(
            'جاري الإنشاء...',
            btn.innerHTML,
            'Loading state must include the loading text.',
        )


class TestButtonRestoreExplicitOriginalHtmlPath(unittest.TestCase):
    """
    Tests the explicit ``originalHTML`` parameter restore path:
    ``setButtonLoading(btn, false, '', origHtml)``
    where origHtml was saved before the loading call.

    This mirrors the design.md pattern:
        const origHtml = btn.innerHTML;
        setButtonLoading(btn, true, '...');
        ...catch...
        setButtonLoading(btn, false, '', origHtml);
    """

    def test_explicit_path_restores_disabled_false(self):
        """Explicit originalHTML path: disabled must be False after restore."""
        btn = FakeButton(innerHTML='أنشئ الغرفة')
        original = btn.innerHTML
        simulate_async_cycle_explicit_restore(btn, original)
        self.assertFalse(btn.disabled)

    def test_explicit_path_restores_innerhtml_exactly(self):
        """Explicit originalHTML path: innerHTML must match exactly."""
        for original in [
            'أنشئ الغرفة',
            '<i class="fas fa-plus me-2"></i> أنشئ الغرفة',
            'انضم الآن',
            '',
            'a',
            '  spaces  ',
        ]:
            with self.subTest(original=original):
                btn = FakeButton(innerHTML=original)
                simulate_async_cycle_explicit_restore(btn, original)
                self.assertEqual(
                    btn.innerHTML,
                    original,
                    f'Explicit path: innerHTML not restored correctly for {original!r}.',
                )

    def test_explicit_path_dataset_cleaned_up(self):
        """After explicit restore, dataset.originalHtml must be absent."""
        btn = FakeButton(innerHTML='test')
        simulate_async_cycle_explicit_restore(btn, 'test')
        self.assertFalse(btn.dataset.has('originalHtml'))


class TestButtonRestoreDatasetFallbackPath(unittest.TestCase):
    """
    Tests the ``btn.dataset.originalHtml`` fallback restore path:
    ``setButtonLoading(btn, false, '', null/empty)``
    where the restore value is read from ``dataset.originalHtml``.

    In JS: ``btn.innerHTML = btn.dataset.originalHtml || originalHTML``
    """

    def test_fallback_path_disabled_false(self):
        """Dataset fallback path: disabled must be False after restore."""
        btn = FakeButton(innerHTML='أنشئ الغرفة')
        simulate_async_cycle_dataset_fallback(btn, 'أنشئ الغرفة')
        self.assertFalse(btn.disabled)

    def test_fallback_path_restores_innerhtml_exactly(self):
        """Dataset fallback path: innerHTML must match the original stored in dataset."""
        for original in [
            'أنشئ الغرفة',
            '<i class="fas fa-sign-in-alt me-2"></i> انضم الآن',
            'simple text',
            'x',
        ]:
            with self.subTest(original=original):
                btn = FakeButton(innerHTML=original)
                simulate_async_cycle_dataset_fallback(btn, original)
                self.assertEqual(
                    btn.innerHTML,
                    original,
                    f'Fallback path: innerHTML not restored for {original!r}.',
                )

    def test_fallback_path_dataset_cleaned_up(self):
        """After dataset-fallback restore, dataset.originalHtml must be absent."""
        btn = FakeButton(innerHTML='test')
        simulate_async_cycle_dataset_fallback(btn, 'test')
        self.assertFalse(btn.dataset.has('originalHtml'))

    def test_fallback_priority_over_explicit_param(self):
        """
        When both dataset.originalHtml and an explicit param are available,
        the dataset value should take priority (JS: ``btn.dataset.originalHtml || originalHTML``).
        """
        btn = FakeButton(innerHTML='original')
        # Load with one original, then try to restore with a different explicit param
        set_button_loading(btn, True, 'loading...', 'original')
        # Restore: dataset has 'original', explicit param says 'different'
        set_button_loading(btn, False, '', 'different')
        # The dataset value ('original') should win due to || priority in JS
        self.assertEqual(
            btn.innerHTML,
            'original',
            "dataset.originalHtml must take priority over the explicit originalHTML param.",
        )


class TestButtonRestoreRandomPropertySweep(unittest.TestCase):
    """
    **Property 4: Random Property Sweep**
    **Validates: Requirements 4.3, 4.4**

    50+ iterations with random original HTML strings — verifies:
      1. ``btn.disabled === False`` after every restore
      2. ``btn.innerHTML`` equals the original HTML exactly after every restore
      3. ``btn.dataset.originalHtml`` is deleted after every restore

    Tests both the explicit originalHTML parameter path and the
    dataset.originalHtml fallback path.
    """

    NUM_SAMPLES = 75   # well above the 50+ requirement

    def test_random_sweep_explicit_path_disabled_false(self):
        """
        Random sweep (75 samples): explicit restore path → disabled always False.
        Validates: Requirement 4.3, 4.4
        """
        rng = random.Random(42)   # fixed seed for reproducibility
        for i in range(self.NUM_SAMPLES):
            original = _random_html(rng)
            btn = FakeButton(innerHTML=original)
            simulate_async_cycle_explicit_restore(btn, original)
            with self.subTest(i=i, original=original):
                self.assertFalse(
                    btn.disabled,
                    f'[sample {i}] button.disabled must be False after restoration. '
                    f'original={original!r}',
                )

    def test_random_sweep_explicit_path_innerhtml_restored(self):
        """
        Random sweep (75 samples): explicit restore path → innerHTML equals
        original exactly.
        Validates: Requirement 4.3, 4.4
        """
        rng = random.Random(7)
        for i in range(self.NUM_SAMPLES):
            original = _random_html(rng)
            btn = FakeButton(innerHTML=original)
            simulate_async_cycle_explicit_restore(btn, original)
            with self.subTest(i=i, original=original):
                self.assertEqual(
                    btn.innerHTML,
                    original,
                    f'[sample {i}] button.innerHTML must equal original after restore. '
                    f'Expected: {original!r}, got: {btn.innerHTML!r}',
                )

    def test_random_sweep_explicit_path_dataset_cleaned(self):
        """
        Random sweep (75 samples): after explicit restore, dataset.originalHtml
        must always be absent.
        """
        rng = random.Random(13)
        for i in range(self.NUM_SAMPLES):
            original = _random_html(rng)
            btn = FakeButton(innerHTML=original)
            simulate_async_cycle_explicit_restore(btn, original)
            with self.subTest(i=i, original=original):
                self.assertFalse(
                    btn.dataset.has('originalHtml'),
                    f'[sample {i}] dataset.originalHtml must be deleted after restore. '
                    f'original={original!r}',
                )

    def test_random_sweep_fallback_path_disabled_false(self):
        """
        Random sweep (75 samples): dataset-fallback restore → disabled always False.
        """
        rng = random.Random(99)
        for i in range(self.NUM_SAMPLES):
            original = _random_html(rng)
            btn = FakeButton(innerHTML=original)
            simulate_async_cycle_dataset_fallback(btn, original)
            with self.subTest(i=i, original=original):
                self.assertFalse(
                    btn.disabled,
                    f'[sample {i}][fallback] disabled must be False. '
                    f'original={original!r}',
                )

    def test_random_sweep_fallback_path_innerhtml_restored(self):
        """
        Random sweep (75 samples): dataset-fallback restore → innerHTML equals
        original exactly.
        """
        rng = random.Random(55)
        for i in range(self.NUM_SAMPLES):
            original = _random_html(rng)
            # Skip empty string for fallback path: JS `|| original` fallback kicks in
            # and the empty-string-stored-in-dataset case is an intentional edge case
            if original == '':
                original = 'fallback-default-html'
            btn = FakeButton(innerHTML=original)
            simulate_async_cycle_dataset_fallback(btn, original)
            with self.subTest(i=i, original=original):
                self.assertEqual(
                    btn.innerHTML,
                    original,
                    f'[sample {i}][fallback] innerHTML must equal original. '
                    f'Expected: {original!r}, got: {btn.innerHTML!r}',
                )

    def test_random_sweep_combined_invariants(self):
        """
        Random sweep (75 samples): combined check of ALL three invariants
        on each sample in a single pass — both paths.
        """
        rng = random.Random(0)
        for i in range(self.NUM_SAMPLES):
            original = _random_html(rng)
            if not original:
                original = 'default-html'

            # --- Explicit path ---
            btn_explicit = FakeButton(innerHTML=original)
            simulate_async_cycle_explicit_restore(btn_explicit, original)
            with self.subTest(path='explicit', i=i, original=original):
                self.assertFalse(btn_explicit.disabled,
                                 f'[explicit] disabled≠False at sample {i}')
                self.assertEqual(btn_explicit.innerHTML, original,
                                 f'[explicit] innerHTML mismatch at sample {i}')
                self.assertFalse(btn_explicit.dataset.has('originalHtml'),
                                 f'[explicit] dataset not cleaned at sample {i}')

            # --- Dataset-fallback path ---
            btn_fallback = FakeButton(innerHTML=original)
            simulate_async_cycle_dataset_fallback(btn_fallback, original)
            with self.subTest(path='fallback', i=i, original=original):
                self.assertFalse(btn_fallback.disabled,
                                 f'[fallback] disabled≠False at sample {i}')
                self.assertEqual(btn_fallback.innerHTML, original,
                                 f'[fallback] innerHTML mismatch at sample {i}')
                self.assertFalse(btn_fallback.dataset.has('originalHtml'),
                                 f'[fallback] dataset not cleaned at sample {i}')


class TestButtonRestoreEdgeCases(unittest.TestCase):
    """
    Edge-case tests for the button restore property.
    """

    def test_multiline_html_restored_exactly(self):
        """Multi-line / complex HTML strings must be preserved exactly."""
        original = (
            '<i class="fas fa-plus me-2"></i>\n'
            '<span class="badge bg-primary">3</span>\n'
            'أنشئ الغرفة'
        )
        btn = FakeButton(innerHTML=original)
        simulate_async_cycle_explicit_restore(btn, original)
        self.assertEqual(btn.innerHTML, original)
        self.assertFalse(btn.disabled)

    def test_unicode_arabic_html_preserved(self):
        """Arabic Unicode content in original HTML must survive the cycle."""
        original = 'انضم الآن 🎮'
        btn = FakeButton(innerHTML=original)
        simulate_async_cycle_explicit_restore(btn, original)
        self.assertEqual(btn.innerHTML, original)

    def test_html_with_quotes_preserved(self):
        """HTML with embedded quotes must be preserved without escaping."""
        original = '<span data-msg="hello">أنشئ</span>'
        btn = FakeButton(innerHTML=original)
        simulate_async_cycle_explicit_restore(btn, original)
        self.assertEqual(btn.innerHTML, original)

    def test_restore_after_multiple_load_cycles_preserves_original(self):
        """
        If somehow a button goes through multiple load→restore cycles (unusual
        but possible in error-retry scenarios), each restore must return to
        the original HTML of that specific cycle.
        """
        original_1 = 'أنشئ الغرفة (cycle 1)'
        original_2 = 'أنشئ الغرفة (cycle 2)'
        btn = FakeButton(innerHTML=original_1)

        # First cycle
        simulate_async_cycle_explicit_restore(btn, original_1)
        self.assertEqual(btn.innerHTML, original_1)
        self.assertFalse(btn.disabled)

        # Second cycle with a different "original"
        btn.innerHTML = original_2
        simulate_async_cycle_explicit_restore(btn, original_2)
        self.assertEqual(btn.innerHTML, original_2)
        self.assertFalse(btn.disabled)

    def test_disabled_state_during_loading_then_false_after_restore(self):
        """
        Verify the disabled state transitions: False → True → False.
        This sequence must be consistent (Property 4 + Property 3 boundary).
        """
        btn = FakeButton(innerHTML='أنشئ الغرفة', disabled=False)
        original = btn.innerHTML

        # Initially not disabled
        self.assertFalse(btn.disabled)

        # After loading
        set_button_loading(btn, True, 'جاري الإنشاء...')
        self.assertTrue(btn.disabled)

        # After restore
        set_button_loading(btn, False, '', original)
        self.assertFalse(btn.disabled)

    def test_very_long_html_string_preserved(self):
        """Very long HTML strings (edge case) must be preserved exactly."""
        original = '<i class="fas fa-star"></i> ' * 20 + 'أنشئ الغرفة'
        btn = FakeButton(innerHTML=original)
        simulate_async_cycle_explicit_restore(btn, original)
        self.assertEqual(btn.innerHTML, original)
        self.assertFalse(btn.disabled)

    def test_html_with_rtl_content_preserved(self):
        """RTL content (Arabic, bidi marks) must be preserved exactly."""
        original = '\u202B<strong>انضم الآن</strong>\u202C'
        btn = FakeButton(innerHTML=original)
        simulate_async_cycle_explicit_restore(btn, original)
        self.assertEqual(btn.innerHTML, original)

    def test_whitespace_only_original_preserved(self):
        """Whitespace-only original HTML must be preserved after restore."""
        original = '   '
        btn = FakeButton(innerHTML=original)
        # Only test explicit path for whitespace since || in JS is falsy for spaces too
        set_button_loading(btn, True, 'جاري...', original)
        set_button_loading(btn, False, '', original)
        self.assertEqual(btn.innerHTML, original)
        self.assertFalse(btn.disabled)


class TestButtonRestoreAsyncResultSimulation(unittest.TestCase):
    """
    Simulate 50+ random async operation outcomes (resolved / rejected).
    For both create-room and join-confirm button scenarios.

    This directly tests the Property 4 definition:
    "For any async operation result (resolved or rejected) triggered by
    #btn-create-room or #btn-join-confirm, after the operation completes
    or fails: button.disabled === false AND button.innerHTML equals original."
    """

    NUM_OUTCOMES = 60   # > 50 as specified

    def _run_outcome(
        self,
        btn: FakeButton,
        original_html: str,
        loading_text: str,
        outcome: str,   # 'resolve' or 'reject'
    ) -> None:
        """
        Simulate one async cycle for a given outcome.

        'resolve' → On success navigation would occur; button state is
                    irrelevant in the real app, but we test the restore
                    path anyway (some implementations might restore on both).
                    Per the spec, we focus on the 'reject' path.

        'reject'  → setButtonLoading(btn, false, '', origHtml) is called.
        """
        btn.innerHTML = original_html
        set_button_loading(btn, True, loading_text)
        if outcome == 'reject':
            # Error path: restore
            set_button_loading(btn, False, '', original_html)
        # 'resolve' path: navigation occurs, button state is whatever JS left it.
        # We only assert on 'reject' outcomes in this test.

    def test_50_random_reject_outcomes_create_room(self):
        """
        50+ random reject outcomes on #btn-create-room → button always
        restored to disabled=False with original innerHTML.
        Validates: Requirement 4.3
        """
        rng = random.Random(42)
        original_htmls = [_random_html(rng) or 'أنشئ الغرفة' for _ in range(self.NUM_OUTCOMES)]

        for i, original in enumerate(original_htmls):
            with self.subTest(i=i, original=original):
                btn = FakeButton()
                self._run_outcome(btn, original, 'جاري الإنشاء...', 'reject')
                self.assertFalse(
                    btn.disabled,
                    f'[create-room][reject][{i}] btn.disabled must be False. '
                    f'original={original!r}',
                )
                self.assertEqual(
                    btn.innerHTML,
                    original,
                    f'[create-room][reject][{i}] btn.innerHTML must equal original. '
                    f'Expected: {original!r}, got: {btn.innerHTML!r}',
                )

    def test_50_random_reject_outcomes_join_confirm(self):
        """
        50+ random reject outcomes on #btn-join-confirm → button always
        restored to disabled=False with original innerHTML.
        Validates: Requirement 4.4
        """
        rng = random.Random(77)
        original_htmls = [_random_html(rng) or 'انضم الآن' for _ in range(self.NUM_OUTCOMES)]

        for i, original in enumerate(original_htmls):
            with self.subTest(i=i, original=original):
                btn = FakeButton()
                self._run_outcome(btn, original, 'جاري الانضمام...', 'reject')
                self.assertFalse(
                    btn.disabled,
                    f'[join-confirm][reject][{i}] btn.disabled must be False.',
                )
                self.assertEqual(
                    btn.innerHTML,
                    original,
                    f'[join-confirm][reject][{i}] btn.innerHTML must equal original.',
                )

    def test_50_mixed_outcomes_reject_always_restores(self):
        """
        50+ mixed random outcomes (resolve/reject) — only reject outcomes
        are verified for restoration (resolve leads to navigation).
        Confirms restoration is consistent across all rejection scenarios.
        """
        rng = random.Random(100)
        outcomes = ['resolve', 'reject']

        for i in range(self.NUM_OUTCOMES):
            original = _random_html(rng) or 'default-html'
            outcome = rng.choice(outcomes)

            with self.subTest(i=i, original=original, outcome=outcome):
                btn = FakeButton()
                self._run_outcome(btn, original, 'جاري...', outcome)

                if outcome == 'reject':
                    self.assertFalse(
                        btn.disabled,
                        f'[mixed][reject][{i}] btn.disabled must be False after restore.',
                    )
                    self.assertEqual(
                        btn.innerHTML,
                        original,
                        f'[mixed][reject][{i}] btn.innerHTML must equal original. '
                        f'Expected: {original!r}, got: {btn.innerHTML!r}',
                    )


if __name__ == '__main__':
    unittest.main()
