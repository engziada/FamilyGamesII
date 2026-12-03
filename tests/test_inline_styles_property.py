"""
Property-Based Test: No Inline Dimension/Font Styles on Targeted Elements
(Property 5 — Validates: Requirements 5.1, 5.3, 5.5, 1.1)

Parses ``templates/game.html`` and ``templates/base.html`` as plain text using
only Python stdlib (re, pathlib, unittest).  No browser or external dependency
is needed.

Targeted elements and forbidden inline-style properties:

  game.html
  ─────────
  #room-code-display
      style attribute must NOT contain: font-size, letter-spacing, width, height

  .progress.timer-progress  (the timer-bar outer div)
      style attribute must NOT contain: width, height

  base.html
  ─────────
  #dark-mode-toggle
      style attribute must be absent, OR must NOT contain: top, left, z-index,
      opacity
"""

import re
import unittest
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT = Path(__file__).parent.parent
GAME_HTML_PATH = ROOT / "templates" / "game.html"
BASE_HTML_PATH = ROOT / "templates" / "base.html"

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def load_file(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def extract_opening_tag(html: str, id_or_pattern: str) -> str | None:
    """
    Return the full opening tag string for the first element whose opening tag
    matches *id_or_pattern* (a regex fragment matched against the tag text).

    Strategy: find the pattern, then walk back/forward to extract the whole
    ``<...>`` opening tag.
    """
    # Find the position where the pattern appears
    match = re.search(id_or_pattern, html)
    if not match:
        return None

    # Walk backwards from the match to find the start of the tag ``<``
    tag_start = html.rfind("<", 0, match.start())
    if tag_start == -1:
        return None

    # Walk forward to find the end of the opening tag ``>``
    # We need to handle attribute values that may contain ``>``; use a
    # simple heuristic: stop at the first ``>`` that is not inside quotes.
    pos = tag_start + 1
    in_single = False
    in_double = False
    while pos < len(html):
        ch = html[pos]
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == ">" and not in_single and not in_double:
            return html[tag_start : pos + 1]
        pos += 1
    return None


def get_style_value(tag: str) -> str | None:
    """
    Extract the value of the ``style`` attribute from an HTML opening tag
    string, or return ``None`` if the attribute is absent.
    """
    # Match style="..." or style='...'
    m = re.search(r'\bstyle\s*=\s*(?:"([^"]*?)"|\'([^\']*?)\')', tag, re.IGNORECASE)
    if not m:
        return None
    return m.group(1) if m.group(1) is not None else m.group(2)


def _css_prop_present(style_value: str, prop: str) -> bool:
    """
    Return True if *prop* (a CSS property name) appears as a key in the
    *style_value* string.  Matches the bare property name followed by an
    optional space and colon, to avoid false positives on substrings.
    """
    pattern = r"(?:^|;)\s*" + re.escape(prop) + r"\s*:"
    return bool(re.search(pattern, style_value, re.IGNORECASE))


# ---------------------------------------------------------------------------
# Test cases
# ---------------------------------------------------------------------------

class TestRoomCodeDisplayNoInlineStyles(unittest.TestCase):
    """
    Property 5 (partial) — #room-code-display in game.html must not carry
    inline font-size, letter-spacing, width, or height.

    Validates: Requirements 5.1, 5.3, 5.5
    """

    def setUp(self):
        self.html = load_file(GAME_HTML_PATH)
        self.tag = extract_opening_tag(self.html, r'\bid="room-code-display"')

    def test_file_exists(self):
        self.assertTrue(
            GAME_HTML_PATH.exists(),
            f"game.html not found at {GAME_HTML_PATH}",
        )

    def test_element_found(self):
        self.assertIsNotNone(
            self.tag,
            'Could not locate the opening tag for #room-code-display in game.html.',
        )

    def test_no_inline_font_size(self):
        """#room-code-display must not have inline font-size."""
        style = get_style_value(self.tag)
        if style is None:
            return  # No style attribute at all — requirement satisfied
        self.assertFalse(
            _css_prop_present(style, "font-size"),
            f"#room-code-display has inline font-size in its style attribute: "
            f"{style!r}. "
            "Move this to the .room-code-display CSS class (Requirement 5.1).",
        )

    def test_no_inline_letter_spacing(self):
        """#room-code-display must not have inline letter-spacing."""
        style = get_style_value(self.tag)
        if style is None:
            return
        self.assertFalse(
            _css_prop_present(style, "letter-spacing"),
            f"#room-code-display has inline letter-spacing in its style attribute: "
            f"{style!r}. "
            "Move this to the .room-code-display CSS class (Requirement 5.1).",
        )

    def test_no_inline_width(self):
        """#room-code-display must not have inline width."""
        style = get_style_value(self.tag)
        if style is None:
            return
        self.assertFalse(
            _css_prop_present(style, "width"),
            f"#room-code-display has inline width in its style attribute: "
            f"{style!r}.",
        )

    def test_no_inline_height(self):
        """#room-code-display must not have inline height."""
        style = get_style_value(self.tag)
        if style is None:
            return
        self.assertFalse(
            _css_prop_present(style, "height"),
            f"#room-code-display has inline height in its style attribute: "
            f"{style!r}.",
        )

    def test_room_code_display_class_present(self):
        """
        Positive check: #room-code-display must carry the .room-code-display
        class so its typography is governed by CSS (Requirement 5.1, 5.2).
        """
        self.assertIsNotNone(self.tag, 'Opening tag for #room-code-display not found.')
        self.assertIn(
            "room-code-display",
            self.tag,
            "#room-code-display is missing the CSS class 'room-code-display'. "
            "The class should carry the font-size/letter-spacing declarations "
            "(Requirement 5.2).",
        )


class TestTimerProgressNoInlineStyles(unittest.TestCase):
    """
    Property 5 (partial) — The .progress.timer-progress div in game.html
    must not carry inline width or height.

    Validates: Requirements 5.3, 5.5
    """

    def setUp(self):
        self.html = load_file(GAME_HTML_PATH)
        # The outer .progress div that also carries .timer-progress
        self.tag = extract_opening_tag(
            self.html,
            r'\bclass\s*=\s*["\'][^"\']*\btimer-progress\b[^"\']*["\']',
        )

    def test_file_exists(self):
        self.assertTrue(
            GAME_HTML_PATH.exists(),
            f"game.html not found at {GAME_HTML_PATH}",
        )

    def test_element_found(self):
        self.assertIsNotNone(
            self.tag,
            'Could not locate the .progress.timer-progress opening tag in game.html. '
            'Ensure the div has class="progress timer-progress".',
        )

    def test_no_inline_width(self):
        """.progress.timer-progress must not have inline width."""
        style = get_style_value(self.tag)
        if style is None:
            return  # No style attribute — requirement satisfied
        self.assertFalse(
            _css_prop_present(style, "width"),
            f".progress.timer-progress has inline width in its style attribute: "
            f"{style!r}. "
            "Move this to the .timer-progress CSS class (Requirement 5.3).",
        )

    def test_no_inline_height(self):
        """.progress.timer-progress must not have inline height."""
        style = get_style_value(self.tag)
        if style is None:
            return
        self.assertFalse(
            _css_prop_present(style, "height"),
            f".progress.timer-progress has inline height in its style attribute: "
            f"{style!r}. "
            "Move this to the .timer-progress CSS class (Requirement 5.3).",
        )

    def test_timer_progress_class_present(self):
        """
        Positive check: the timer-bar outer div must carry both 'progress' and
        'timer-progress' classes (Requirement 5.3, 5.4).
        """
        self.assertIsNotNone(self.tag, 'Opening tag for .timer-progress not found.')
        # Both classes must be present
        self.assertIn(
            "progress",
            self.tag,
            "Timer-bar div is missing the 'progress' class.",
        )
        self.assertIn(
            "timer-progress",
            self.tag,
            "Timer-bar div is missing the 'timer-progress' class.",
        )


class TestDarkModeToggleNoInlineStyles(unittest.TestCase):
    """
    Property 5 (Requirement 1.1 extension) — #dark-mode-toggle in base.html
    must not carry inline top, left, z-index, or opacity positioning styles.

    Validates: Requirement 1.1
    """

    def setUp(self):
        self.html = load_file(BASE_HTML_PATH)
        self.tag = extract_opening_tag(self.html, r'\bid="dark-mode-toggle"')

    def test_file_exists(self):
        self.assertTrue(
            BASE_HTML_PATH.exists(),
            f"base.html not found at {BASE_HTML_PATH}",
        )

    def test_element_found(self):
        self.assertIsNotNone(
            self.tag,
            'Could not locate the opening tag for #dark-mode-toggle in base.html.',
        )

    def test_no_inline_top(self):
        """#dark-mode-toggle must not have inline top positioning."""
        style = get_style_value(self.tag)
        if style is None:
            return  # No style attribute — requirement satisfied
        self.assertFalse(
            _css_prop_present(style, "top"),
            f"#dark-mode-toggle has inline top in its style attribute: "
            f"{style!r}. "
            "Use the .dark-mode-toggle CSS class with var(--space-2) (Requirement 1.1).",
        )

    def test_no_inline_left(self):
        """#dark-mode-toggle must not have inline left positioning."""
        style = get_style_value(self.tag)
        if style is None:
            return
        self.assertFalse(
            _css_prop_present(style, "left"),
            f"#dark-mode-toggle has inline left in its style attribute: "
            f"{style!r}. "
            "Use the .dark-mode-toggle CSS class with var(--space-2) (Requirement 1.1).",
        )

    def test_no_inline_z_index(self):
        """#dark-mode-toggle must not have inline z-index."""
        style = get_style_value(self.tag)
        if style is None:
            return
        self.assertFalse(
            _css_prop_present(style, "z-index"),
            f"#dark-mode-toggle has inline z-index in its style attribute: "
            f"{style!r}. "
            "Use var(--z-fixed) inside .dark-mode-toggle CSS class (Requirement 1.1).",
        )

    def test_no_inline_opacity(self):
        """#dark-mode-toggle must not have inline opacity."""
        style = get_style_value(self.tag)
        if style is None:
            return
        self.assertFalse(
            _css_prop_present(style, "opacity"),
            f"#dark-mode-toggle has inline opacity in its style attribute: "
            f"{style!r}. "
            "Use var(--opacity-subtle) inside .dark-mode-toggle CSS class (Requirement 1.4).",
        )

    def test_dark_mode_toggle_class_present(self):
        """
        Positive check: #dark-mode-toggle must carry the .dark-mode-toggle class
        so its positioning is governed by CSS tokens (Requirement 1.1, 1.2).
        """
        self.assertIsNotNone(
            self.tag, 'Opening tag for #dark-mode-toggle not found.'
        )
        self.assertIn(
            "dark-mode-toggle",
            self.tag,
            "#dark-mode-toggle button is missing the 'dark-mode-toggle' CSS class. "
            "This class should carry position/z-index/opacity declarations via tokens "
            "(Requirement 1.2).",
        )


if __name__ == "__main__":
    unittest.main()
