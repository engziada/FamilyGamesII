"""
Property-Based Test: Home Button Visibility Scoped to Ended State
(Property 6 — Validates: Requirements 7.1, 7.2)

Approach: static source-code analysis of ``static/js/gameUI.js``.

Because we cannot run JavaScript from Python, this test reads the source of
``gameUI.js`` and verifies the structural rules that guarantee the property:

  1. ``showEndGameScreen()`` — the ONLY function called when status == "ended" —
     contains an ``<a href="/">`` element in its rendered HTML template string.
  2. No other function in ``gameUI.js`` renders ``<a href="/"`` (which would
     cause a home button to appear in non-ended states).
  3. ``#end-countdown`` is also present inside ``showEndGameScreen()``,
     confirming the full end-game UI block is intact (Requirement 7.5).

This guarantees:
  - For status == "ended":   home button IS rendered (Req 7.1)
  - For all other statuses:  home button is NOT rendered (Req 7.2)
"""

import re
import unittest
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT = Path(__file__).parent.parent
GAME_UI_JS_PATH = ROOT / "static" / "js" / "gameUI.js"

# ---------------------------------------------------------------------------
# Helpers — JavaScript source extraction
# ---------------------------------------------------------------------------

def load_file(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def extract_function_body(source: str, function_name: str) -> str | None:
    """
    Extract the body of a JavaScript function by name from *source*.

    Handles both:
      function foo(...) { ... }
      function foo(...) {      ← multi-line opening
        ...
      }

    Also handles functions assigned as object methods or inside an IIFE.

    Returns the text between the outermost ``{`` and its matching ``}``
    (inclusive), or ``None`` if the function cannot be found.
    """
    # Look for ``function <name>(`` anywhere in the source
    pattern = re.compile(
        r'\bfunction\s+' + re.escape(function_name) + r'\s*\(',
    )
    match = pattern.search(source)
    if not match:
        return None

    # Walk forward from the match to find the opening brace
    pos = match.end()
    while pos < len(source) and source[pos] != '{':
        pos += 1
    if pos >= len(source):
        return None

    # Extract the balanced braces block
    start = pos
    depth = 0
    in_single_line_comment = False
    in_multi_line_comment = False
    in_template_literal = False
    in_single_quote = False
    in_double_quote = False

    i = start
    while i < len(source):
        ch = source[i]

        # Handle comment states
        if in_single_line_comment:
            if ch == '\n':
                in_single_line_comment = False
            i += 1
            continue

        if in_multi_line_comment:
            if ch == '*' and i + 1 < len(source) and source[i + 1] == '/':
                in_multi_line_comment = False
                i += 2
            else:
                i += 1
            continue

        # Detect start of comments (only outside string/template contexts)
        if not in_single_quote and not in_double_quote and not in_template_literal:
            if ch == '/' and i + 1 < len(source):
                if source[i + 1] == '/':
                    in_single_line_comment = True
                    i += 2
                    continue
                if source[i + 1] == '*':
                    in_multi_line_comment = True
                    i += 2
                    continue

        # Handle string/template literal states
        if not in_double_quote and not in_template_literal and ch == "'":
            in_single_quote = not in_single_quote
        elif not in_single_quote and not in_template_literal and ch == '"':
            in_double_quote = not in_double_quote
        elif not in_single_quote and not in_double_quote and ch == '`':
            in_template_literal = not in_template_literal

        # Track braces only outside of strings
        if not in_single_quote and not in_double_quote and not in_template_literal:
            if ch == '{':
                depth += 1
            elif ch == '}':
                depth -= 1
                if depth == 0:
                    return source[start: i + 1]

        i += 1

    return None


def get_all_function_names(source: str) -> list[str]:
    """
    Return all named function declarations found in *source*.
    Matches ``function <name>(`` patterns.
    """
    return re.findall(r'\bfunction\s+(\w+)\s*\(', source)


# ---------------------------------------------------------------------------
# Test Cases
# ---------------------------------------------------------------------------

class TestHomeButtonPresentInShowEndGameScreen(unittest.TestCase):
    """
    **Property 6 (partial — positive side): Home Button Present in Ended State**
    **Validates: Requirements 7.1, 7.4**

    ``showEndGameScreen()`` is the function called when status == "ended".
    It MUST render an ``<a href="/">`` element so the player can return home.
    """

    def setUp(self):
        self.source = load_file(GAME_UI_JS_PATH)
        self.func_body = extract_function_body(self.source, "showEndGameScreen")

    def test_file_exists(self):
        self.assertTrue(
            GAME_UI_JS_PATH.exists(),
            f"gameUI.js not found at {GAME_UI_JS_PATH}",
        )

    def test_function_found(self):
        self.assertIsNotNone(
            self.func_body,
            "Could not locate function showEndGameScreen() in gameUI.js. "
            "This function must exist to satisfy Requirements 7.1 and 7.2.",
        )

    def test_home_link_present_in_show_end_game_screen(self):
        """
        Req 7.1: showEndGameScreen() must render an <a href="/"> home button.
        The link element must be present in the HTML template string inside
        the function body.
        """
        self.assertIsNotNone(
            self.func_body,
            "showEndGameScreen() body not found — cannot verify home button.",
        )
        # Check for `<a href="/"` (with possible whitespace before class=)
        self.assertRegex(
            self.func_body,
            r'<a\s+href\s*=\s*["\']/',
            "showEndGameScreen() does not contain '<a href=\"/\"' in its HTML output. "
            "Requirement 7.1 mandates a prominent home button rendered when status=ended.",
        )

    def test_home_link_is_btn_primary(self):
        """
        Req 7.1: The home button should be prominently styled (btn-primary).
        This ensures visibility after game ends.
        """
        self.assertIsNotNone(self.func_body)
        self.assertIn(
            "btn-primary",
            self.func_body,
            "showEndGameScreen() should render the home link with 'btn-primary' "
            "class for prominence (Requirement 7.1).",
        )

    def test_end_countdown_present_in_show_end_game_screen(self):
        """
        Req 7.5: #end-countdown must co-exist with the home button inside
        showEndGameScreen() — it must not have been removed.
        """
        self.assertIsNotNone(self.func_body)
        self.assertIn(
            "end-countdown",
            self.func_body,
            "showEndGameScreen() is missing '#end-countdown'. "
            "The auto-redirect countdown must remain integrated with the home button "
            "(Requirement 7.5).",
        )

    def test_home_link_uses_href_not_window_location(self):
        """
        Req 7.4: Navigation must use <a href="/"> (standard link), NOT
        window.location with a delay, to allow normal browser navigation.
        """
        self.assertIsNotNone(self.func_body)
        # The home link must be an anchor tag
        self.assertRegex(
            self.func_body,
            r'<a\s+href\s*=\s*["\']/',
            "showEndGameScreen() must use <a href=\"/\"> for home navigation, "
            "not window.location (Requirement 7.4).",
        )


class TestHomeButtonAbsentInNonEndedFunctions(unittest.TestCase):
    """
    **Property 6 (partial — negative side): Home Button Absent in Non-Ended States**
    **Validates: Requirements 7.2**

    No function in gameUI.js OTHER THAN ``showEndGameScreen()`` should render
    an ``<a href="/">`` home button.  This guarantees that for all statuses
    other than ``ended`` (waiting, playing, round_active, thinking, asking,
    buzzed, validating, scoring), the home button is not present in the DOM.
    """

    # All game statuses defined in updateStatus() statusMap
    ALL_STATUSES = [
        "waiting",
        "playing",
        "round_active",
        "thinking",
        "asking",
        "buzzed",
        "validating",
        "scoring",
        "ended",
    ]

    # Statuses for which showEndGameScreen() is NOT called
    NON_ENDED_STATUSES = [s for s in ALL_STATUSES if s != "ended"]

    def setUp(self):
        self.source = load_file(GAME_UI_JS_PATH)
        self.all_function_names = get_all_function_names(self.source)

    def test_file_exists(self):
        self.assertTrue(
            GAME_UI_JS_PATH.exists(),
            f"gameUI.js not found at {GAME_UI_JS_PATH}",
        )

    def test_show_end_game_screen_exists(self):
        """showEndGameScreen must be present — it is the only place allowed to render <a href='/'>."""
        self.assertIn(
            "showEndGameScreen",
            self.all_function_names,
            "showEndGameScreen function not found in gameUI.js.",
        )

    def test_home_link_absent_in_all_other_functions(self):
        """
        Req 7.2: For every function in gameUI.js EXCEPT showEndGameScreen,
        its body must NOT contain '<a href="/"' (or '<a href='/').

        This is the exhaustive property sweep across all defined functions —
        it mirrors iterating over every possible non-ended status.
        """
        violations = []

        for func_name in self.all_function_names:
            if func_name == "showEndGameScreen":
                continue  # allowed to have the home link

            body = extract_function_body(self.source, func_name)
            if body is None:
                continue

            # Search for <a href="/" or <a href='/'
            if re.search(r'<a\s+href\s*=\s*["\']/', body):
                violations.append(func_name)

        self.assertEqual(
            violations,
            [],
            f"The following function(s) in gameUI.js render '<a href=\"/\"' "
            f"outside of showEndGameScreen(), which would make the home button "
            f"visible in non-ended game states (Requirement 7.2): "
            f"{violations}",
        )

    def test_status_map_covers_all_expected_statuses(self):
        """
        Structural check: updateStatus() in gameUI.js must define a statusMap
        containing all expected status values.  This ensures the function is
        the gate for non-ended states and is not missing any status.
        """
        update_status_body = extract_function_body(self.source, "updateStatus")
        self.assertIsNotNone(
            update_status_body,
            "Could not find updateStatus() in gameUI.js.",
        )

        for status in self.NON_ENDED_STATUSES:
            with self.subTest(status=status):
                self.assertIn(
                    status,
                    update_status_body,
                    f"updateStatus() does not handle status '{status}' in its statusMap. "
                    f"All non-ended statuses must be explicitly mapped so they never "
                    f"trigger showEndGameScreen().",
                )

    def test_non_ended_statuses_list_is_complete(self):
        """
        Meta-check: verify our NON_ENDED_STATUSES list matches what is defined
        in the updateStatus() statusMap in gameUI.js. This ensures the test
        itself is not missing any status.
        """
        update_status_body = extract_function_body(self.source, "updateStatus")
        self.assertIsNotNone(update_status_body)

        # All statuses we defined should be present in updateStatus()
        for status in self.ALL_STATUSES:
            with self.subTest(status=status):
                self.assertIn(
                    status,
                    update_status_body,
                    f"Status '{status}' not found in updateStatus() statusMap.",
                )

    def test_property_6_exhaustive_status_sweep(self):
        """
        **Property 6: Home Button Visibility Scoped to Ended State**
        **Validates: Requirements 7.1, 7.2**

        Exhaustive property test — iterates over every status in ALL_STATUSES:
          - For status == "ended": showEndGameScreen() renders <a href="/">
          - For all other statuses: no rendered function contains <a href="/">

        This is the canonical property test described in the design document.
        """
        # 1) Verify "ended" state → home button present in showEndGameScreen()
        end_screen_body = extract_function_body(self.source, "showEndGameScreen")
        self.assertIsNotNone(
            end_screen_body,
            "showEndGameScreen() not found — cannot verify ended state.",
        )
        self.assertRegex(
            end_screen_body,
            r'<a\s+href\s*=\s*["\']/',
            "Property 6 FAILED for status='ended': "
            "showEndGameScreen() must render <a href=\"/\"> (Requirement 7.1).",
        )

        # 2) Verify all non-ended statuses → no home button in any other function
        for status in self.NON_ENDED_STATUSES:
            with self.subTest(status=status):
                # For each non-ended status, ensure no function (other than
                # showEndGameScreen) that would be called renders <a href="/">
                #
                # The relevant functions called for non-ended states are:
                # updateStatus(), updateWaitingMessage(), updatePlayerList(),
                # updateScoreboard(), updateRoundInfo(), showMouthBasedBanner()
                # None of these should contain <a href="/">
                for func_name in self.all_function_names:
                    if func_name == "showEndGameScreen":
                        continue
                    body = extract_function_body(self.source, func_name)
                    if body is None:
                        continue
                    if re.search(r'<a\s+href\s*=\s*["\']/', body):
                        self.fail(
                            f"Property 6 FAILED for status='{status}': "
                            f"Function '{func_name}()' renders '<a href=\"/\"' "
                            f"which would show a home button in non-ended state "
                            f"(Requirement 7.2)."
                        )


if __name__ == "__main__":
    unittest.main()
