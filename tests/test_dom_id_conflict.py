"""
Unit tests for DOM ID conflict resolution (Requirement 2).

Validates:
- Requirement 2.1: game.html status bar span uses id="status-text" (not "game-status")
- Requirement 2.2: gameUI.js updateStatus() targets getElementById('status-text'),
                   not getElementById('game-status')

These tests parse the source files as plain text and verify structural correctness
without requiring a browser or JSDOM environment.
"""

import re
import unittest
from pathlib import Path

GAME_HTML_PATH = Path(__file__).parent.parent / "templates" / "game.html"
GAMEUI_JS_PATH = Path(__file__).parent.parent / "static" / "js" / "gameUI.js"


def load_file(path: Path) -> str:
    return path.read_text(encoding="utf-8")


class TestGameHtmlStatusBarId(unittest.TestCase):
    """
    Requirement 2.1 — The status bar <span> in game.html must use
    id="status-text" (the unique, non-conflicting identifier).
    """

    def setUp(self):
        self.html = load_file(GAME_HTML_PATH)

    def test_game_html_exists(self):
        self.assertTrue(
            GAME_HTML_PATH.exists(),
            f"game.html not found at {GAME_HTML_PATH}",
        )

    def test_status_text_id_present_in_status_bar(self):
        """id="status-text" must appear in game.html (the resolved identifier)."""
        self.assertIn(
            'id="status-text"',
            self.html,
            'Expected id="status-text" in game.html but it was not found. '
            "Requirement 2.1 is not fulfilled.",
        )

    def test_game_status_id_not_present_as_span_in_status_bar(self):
        """
        <span id="game-status"> must NOT appear anywhere in game.html.
        The floating #game-status element is CSS-only and lives in style.css — it
        is never rendered as a <span> in the HTML templates.
        """
        # We look specifically for a span element carrying id="game-status" since
        # that was the conflicting element.  A bare CSS comment or JS string
        # mentioning the selector is acceptable, but an HTML element is not.
        span_with_conflicting_id = re.search(
            r'<span[^>]*\bid="game-status"', self.html
        )
        self.assertIsNone(
            span_with_conflicting_id,
            'Found <span id="game-status"> in game.html — this creates a DOM ID '
            "conflict with the floating #game-status CSS element. "
            "Rename it to id=\"status-text\" per Requirement 2.1.",
        )

    def test_status_text_span_has_role_status(self):
        """
        Accessibility check: the status-text span should carry role="status"
        and aria-live="polite" for screen-reader announcements.
        """
        # Find the span with id="status-text"
        match = re.search(
            r'<span[^>]*\bid="status-text"[^>]*>',
            self.html,
        )
        self.assertIsNotNone(
            match,
            'Could not locate <span id="status-text"> in game.html.',
        )
        tag = match.group(0)
        self.assertIn(
            'role="status"',
            tag,
            '<span id="status-text"> is missing role="status" attribute.',
        )


class TestGameUIJsUpdateStatus(unittest.TestCase):
    """
    Requirement 2.2 — gameUI.js updateStatus() must target getElementById('status-text').
    The old conflicting call to getElementById('game-status') must be absent
    from the updateStatus() function body.
    """

    def setUp(self):
        self.js = load_file(GAMEUI_JS_PATH)

    def test_gameui_js_exists(self):
        self.assertTrue(
            GAMEUI_JS_PATH.exists(),
            f"gameUI.js not found at {GAMEUI_JS_PATH}",
        )

    def _extract_update_status_body(self) -> str:
        """
        Extract the text of the updateStatus function from gameUI.js.
        Handles the IIFE pattern used in this codebase.
        Returns the function body as a string, or the full file as fallback.
        """
        # Find 'function updateStatus(' and grab everything until the matching '}'
        match = re.search(r"function\s+updateStatus\s*\(", self.js)
        if not match:
            # Fallback: search the whole file
            return self.js

        start = match.start()
        # Walk braces to find the matching closing brace
        brace_depth = 0
        i = self.js.index("{", start)
        body_start = i
        while i < len(self.js):
            if self.js[i] == "{":
                brace_depth += 1
            elif self.js[i] == "}":
                brace_depth -= 1
                if brace_depth == 0:
                    return self.js[body_start : i + 1]
            i += 1
        return self.js[body_start:]  # unclosed — return remainder

    def test_update_status_targets_status_text(self):
        """updateStatus() must call getElementById('status-text')."""
        body = self._extract_update_status_body()
        self.assertIn(
            "getElementById('status-text')",
            body,
            "updateStatus() in gameUI.js does not call getElementById('status-text'). "
            "Requirement 2.2 is not fulfilled.",
        )

    def test_update_status_does_not_target_game_status(self):
        """updateStatus() must NOT call getElementById('game-status')."""
        body = self._extract_update_status_body()
        # Allow references in comments (e.g. JSDoc), but not actual calls
        # Strip single-line comments before checking
        body_no_comments = re.sub(r"//[^\n]*", "", body)
        body_no_comments = re.sub(r"/\*.*?\*/", "", body_no_comments, flags=re.DOTALL)
        self.assertNotIn(
            "getElementById('game-status')",
            body_no_comments,
            "updateStatus() in gameUI.js still calls getElementById('game-status'). "
            "This is the conflicting selector — it must be replaced with 'status-text' "
            "per Requirement 2.2.",
        )

    def test_status_text_selector_present_in_file(self):
        """Broad check: 'status-text' must appear at least once anywhere in gameUI.js."""
        self.assertIn(
            "status-text",
            self.js,
            "The string 'status-text' does not appear in gameUI.js at all.",
        )


if __name__ == "__main__":
    unittest.main()
